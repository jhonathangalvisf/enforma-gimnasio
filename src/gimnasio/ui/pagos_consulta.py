"""Pestañas del módulo Pagos: consultar pagos (por cliente y por fecha de pago) y
borrar pagos (hasta una fecha o de un solo cliente; solo el administrador con la clave
de seguridad)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QStackedWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from gimnasio.formato import fecha, fecha_hora_local, pesos
from gimnasio.servicios.contenedor import Servicios
from gimnasio.servicios.errores import ErrorNegocio
from gimnasio.servicios.pagos import CONCEPTOS, METODOS, ConsultaPagos, FiltrosPagos
from gimnasio.servicios.permisos import Permiso, UsuarioActual
from gimnasio.ui.comunes import boton, celda, confirmar, etiqueta, mostrar_error, tabla
from gimnasio.ui.dialogos import campo_clave
from gimnasio.ui.pagos import abrir_archivo, abrir_recibo, campo_fecha, leer_fecha


class PestanaConsultaPagos(QWidget):
    """Pagos por cliente y/o rango de fechas de pago, con exportación y recibos.
    Recepción solo consulta los pagos de un cliente."""

    COLUMNAS = ["Fecha y hora", "Recibo", "Cliente", "Concepto", "Detalle", "Método",
                "Referencia", "Monto", "Registró", "Estado"]

    def __init__(self, servicios: Servicios, actual: UsuarioActual,
                 autorizacion: Callable[[], object] = lambda: None):
        super().__init__()
        self._servicios, self._actual = servicios, actual
        # La autorización del administrador con la que Recepción abrió el módulo.
        self._autorizacion = autorizacion
        self.abrir: Callable[[Path], None] = abrir_archivo
        self.elegir_ruta: Callable[[str, str], str | None] = self._elegir_ruta
        self.cliente_id: int | None = None
        self.consulta: ConsultaPagos | None = None
        self._general = actual.puede(Permiso.REPORTES_TODOS)
        capa = QVBoxLayout(self)

        fila1 = QHBoxLayout()
        self.campo_cliente = QLineEdit()
        self.campo_cliente.setPlaceholderText("Código, nombre o documento del cliente")
        self.boton_cliente = boton("Buscar cliente")
        self.boton_quitar_cliente = boton("Todos los clientes")
        self.etiqueta_cliente = etiqueta("", "textoSuave")
        fila1.addWidget(QLabel("Cliente"))
        fila1.addWidget(self.campo_cliente, 1)
        fila1.addWidget(self.boton_cliente)
        fila1.addWidget(self.boton_quitar_cliente)
        self.boton_quitar_cliente.setVisible(self._general)
        capa.addLayout(fila1)
        capa.addWidget(self.etiqueta_cliente)

        fila2 = QHBoxLayout()
        hoy = servicios.pagos.hoy()
        self.campo_desde = campo_fecha(hoy.replace(day=1))
        self.campo_hasta = campo_fecha(hoy)
        self.todas_fechas = QCheckBox("Todas las fechas")
        self.campo_metodo = QComboBox()
        self.campo_metodo.addItem("Todos los métodos", None)
        for clave, texto in METODOS.items():
            self.campo_metodo.addItem(texto, clave)
        self.campo_concepto = QComboBox()
        self.campo_concepto.addItem("Todos los conceptos", None)
        for clave, texto in CONCEPTOS.items():
            self.campo_concepto.addItem(texto, clave)
        self.boton_consultar = boton("Consultar", principal=True)
        for texto, w in (("Fecha de pago desde", self.campo_desde), ("hasta", self.campo_hasta)):
            fila2.addWidget(QLabel(texto))
            fila2.addWidget(w)
        fila2.addWidget(self.todas_fechas)
        fila2.addStretch()
        capa.addLayout(fila2)
        # Segunda fila de filtros: así caben en un portátil.
        fila2 = QHBoxLayout()
        fila2.addWidget(self.campo_metodo)
        fila2.addWidget(self.campo_concepto)
        fila2.addWidget(self.boton_consultar)
        fila2.addStretch()
        capa.addLayout(fila2)

        self.resumen = etiqueta(
            "Elija un cliente para ver sus pagos." if not self._general
            else "Elija los filtros y presione Consultar.", "textoSuave")
        capa.addWidget(self.resumen)
        self.tabla = tabla(self.COLUMNAS)
        capa.addWidget(self.tabla, 1)
        botones = QHBoxLayout()
        self.boton_recibo = boton("Ver / imprimir recibo")
        self.boton_excel = boton("Exportar a Excel")
        self.boton_pdf = boton("Exportar a PDF")
        for b in (self.boton_recibo, self.boton_excel, self.boton_pdf):
            botones.addWidget(b)
        botones.addStretch()
        capa.addLayout(botones)

        self.campo_cliente.returnPressed.connect(self.buscar_cliente)
        self.boton_cliente.clicked.connect(self.buscar_cliente)
        self.boton_quitar_cliente.clicked.connect(self.quitar_cliente)
        self.todas_fechas.toggled.connect(self._al_cambiar_todas)
        self.boton_consultar.clicked.connect(self.consultar)
        self.boton_recibo.clicked.connect(self.ver_recibo)
        self.tabla.doubleClicked.connect(self.ver_recibo)
        self.boton_excel.clicked.connect(lambda: self.exportar("xlsx"))
        self.boton_pdf.clicked.connect(lambda: self.exportar("pdf"))

    def _al_cambiar_todas(self, todas: bool) -> None:
        self.campo_desde.setEnabled(not todas)
        self.campo_hasta.setEnabled(not todas)

    def filtros(self) -> FiltrosPagos:
        todas = self.todas_fechas.isChecked()
        return FiltrosPagos(
            cliente_id=self.cliente_id,
            desde=None if todas else leer_fecha(self.campo_desde),
            hasta=None if todas else leer_fecha(self.campo_hasta),
            metodo=self.campo_metodo.currentData(), concepto=self.campo_concepto.currentData(),
        )

    def buscar_cliente(self) -> None:
        texto = self.campo_cliente.text().strip()
        if not texto:
            return
        try:
            filas = self._servicios.clientes.buscar_rapido(self._actual, texto)
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return
        if not filas:
            self.etiqueta_cliente.setText(f"No se encontró ningún cliente con «{texto}».")
            return
        elegido = filas[0]
        if len(filas) > 1:
            from gimnasio.ui.clientes import DialogoElegirCliente

            dialogo = DialogoElegirCliente(filas, texto, padre=self, texto_boton="Elegir")
            if not dialogo.exec():
                return
            elegido = next(f for f in filas if f.id == dialogo.cliente_id)
        self.elegir_cliente(elegido.id, f"{elegido.codigo} · {elegido.nombres} {elegido.apellidos}")

    def elegir_cliente(self, cliente_id: int, descripcion: str) -> None:
        self.cliente_id = cliente_id
        self.etiqueta_cliente.setText(f"Pagos de {descripcion}")
        self.campo_cliente.clear()
        self.todas_fechas.setChecked(True)  # por cliente, por defecto todo su historial
        self.consultar()

    def quitar_cliente(self) -> None:
        self.cliente_id = None
        self.etiqueta_cliente.setText("")

    def consultar(self) -> None:
        try:
            self.consulta = self._servicios.pagos.consultar_pagos(
                self._actual, self.filtros(), autorizacion=self._autorizacion())
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return
        c = self.consulta
        texto = f"{c.cantidad} pagos válidos · total {pesos(c.total)}"
        if c.anulados_cantidad:
            texto += f" · {c.anulados_cantidad} anulados por {pesos(c.anulados_monto)} (no suman)"
        if c.truncada:
            texto += f" · se muestran los {len(c.filas)} más recientes (exporte para verlos todos)"
        self.resumen.setText(texto)
        self.tabla.setSortingEnabled(False)
        self.tabla.setRowCount(len(c.filas))
        for i, f in enumerate(c.filas):
            valores = [
                celda(fecha_hora_local(f.fecha_hora), f.pago_id, orden=f.fecha_hora),
                celda(f.recibo), celda(f"{f.cliente_codigo} · {f.cliente_nombre}"),
                celda(CONCEPTOS[f.concepto]), celda(f.detalle), celda(METODOS[f.metodo]),
                celda(f.referencia), celda(pesos(f.monto), orden=f.monto), celda(f.usuario),
                celda(f"Anulado: {f.motivo_anulacion}" if f.anulado else "Válido"),
            ]
            for j, item in enumerate(valores):
                if f.anulado:
                    item.setForeground(Qt.GlobalColor.darkRed)
                self.tabla.setItem(i, j, item)
        self.tabla.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.tabla.setSortingEnabled(True)

    def pago_seleccionado(self) -> int | None:
        filas = self.tabla.selectionModel().selectedRows()
        if not filas:
            return None
        return self.tabla.item(filas[0].row(), 0).data(Qt.ItemDataRole.UserRole)

    def ver_recibo(self) -> None:
        pago_id = self.pago_seleccionado()
        if pago_id:
            abrir_recibo(self, self._servicios, self._actual, pago_id, self.abrir)

    def _elegir_ruta(self, formato: str, sugerido: str) -> str | None:
        filtro = "Excel (*.xlsx)" if formato == "xlsx" else "PDF (*.pdf)"
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar consulta", sugerido, filtro)
        return ruta or None

    def exportar(self, formato: str) -> Path | None:
        carpeta = self._servicios.reportes.carpeta_reportes()
        sugerido = str(carpeta / f"consulta_pagos_{self._servicios.pagos.hoy():%Y%m%d}.{formato}")
        ruta = self.elegir_ruta(formato, sugerido)
        if not ruta:
            return None
        try:
            destino = self._servicios.pagos.exportar_consulta(
                self._actual, self.filtros(), ruta, formato, autorizacion=self._autorizacion())
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return None
        self.abrir(destino)
        return destino


class PestanaDepuracion(QWidget):
    """Borrar pagos hasta una fecha o los de un solo cliente. Bloqueada con la clave de
    seguridad del dueño."""

    COLUMNAS_CLIENTE = ["Borrar", "Fecha y hora", "Recibo", "Concepto", "Detalle", "Método",
                        "Monto", "Estado"]

    def __init__(self, servicios: Servicios, actual: UsuarioActual,
                 confirmar_borrado: Callable[[QWidget, str, str], bool] = confirmar):
        super().__init__()
        self._servicios, self._actual = servicios, actual
        self._confirmar = confirmar_borrado
        self._clave: str | None = None  # solo en memoria mientras está abierto
        capa = QVBoxLayout(self)
        capa.addWidget(etiqueta(
            "Aquí se borran pagos: los antiguos hasta una fecha, o los de un solo cliente. "
            "Antes de borrar se hace siempre una copia de seguridad cifrada y un Excel con todo "
            "lo que se quita, y la numeración de recibos nunca se repite.", "textoSuave"))
        self.paginas = QStackedWidget()
        capa.addWidget(self.paginas, 1)

        # Página 0: crear la clave de seguridad.
        crear = QGroupBox("Crear la clave de seguridad")
        f0 = QFormLayout(crear)
        self.campo_clave_admin = campo_clave("su contraseña de inicio de sesión")
        self.campo_nueva = campo_clave("mínimo 8 caracteres, distinta de su contraseña")
        self.campo_confirmar = campo_clave()
        f0.addRow("Contraseña de administrador", self.campo_clave_admin)
        f0.addRow("Nueva clave de seguridad", self.campo_nueva)
        f0.addRow("Repetir clave", self.campo_confirmar)
        self.boton_crear = boton("Guardar clave", principal=True)
        f0.addRow("", self.boton_crear)
        self.paginas.addWidget(_envolver(crear))

        # Página 1: pedir la clave.
        pedir = QGroupBox("Apartado protegido")
        f1 = QFormLayout(pedir)
        self.campo_clave = campo_clave("clave de seguridad")
        self.boton_entrar = boton("Entrar", principal=True)
        f1.addRow("Clave de seguridad", self.campo_clave)
        f1.addRow("", self.boton_entrar)
        self.paginas.addWidget(_envolver(pedir))

        # Página 2: borrar hasta una fecha o los pagos de un cliente.
        trabajo = QWidget()
        c2 = QVBoxLayout(trabajo)
        self.modos = QTabWidget()
        c2.addWidget(self.modos, 1)

        por_fecha = QWidget()
        cf = QVBoxLayout(por_fecha)
        cf.addWidget(etiqueta(
            "Se borran todos los pagos hasta esa fecha. El vencimiento de los clientes no "
            "cambia. Los pagos de hoy no se borran: se anulan desde la ficha del cliente.",
            "textoSuave"))
        f2 = QFormLayout()
        self.campo_corte = campo_fecha(self._ayer())
        self.campo_motivo = QLineEdit()
        self.campo_motivo.setMaxLength(200)
        self.campo_motivo.setPlaceholderText("Por ejemplo: aligerar historial de años anteriores")
        f2.addRow("Borrar pagos hasta el (incluido)", self.campo_corte)
        f2.addRow("Motivo", self.campo_motivo)
        cf.addLayout(f2)
        fila = QHBoxLayout()
        self.boton_vista = boton("Ver qué se borraría")
        self.boton_borrar = boton("Borrar pagos…")
        self.boton_borrar.setEnabled(False)
        for b in (self.boton_vista, self.boton_borrar):
            fila.addWidget(b)
        fila.addStretch()
        cf.addLayout(fila)
        self.vista = etiqueta("", None)
        cf.addWidget(self.vista)
        cf.addStretch()
        self.modos.addTab(por_fecha, "Hasta una fecha")

        por_cliente = QWidget()
        cc = QVBoxLayout(por_cliente)
        cc.addWidget(etiqueta(
            "Escriba el código del cliente, marque los pagos que quiere borrar y escriba el "
            "motivo. Si borra el pago de una mensualidad, se borra esa mensualidad y el "
            "vencimiento del cliente vuelve al de la anterior. Los pagos de hoy no se borran: "
            "se anulan desde la ficha del cliente.", "textoSuave"))
        fila_codigo = QHBoxLayout()
        self.campo_codigo_cliente = QLineEdit()
        self.campo_codigo_cliente.setMaxLength(30)
        self.campo_codigo_cliente.setPlaceholderText("Código del cliente")
        self.boton_buscar_cliente = boton("Buscar pagos", principal=True)
        fila_codigo.addWidget(self.campo_codigo_cliente)
        fila_codigo.addWidget(self.boton_buscar_cliente)
        fila_codigo.addStretch()
        cc.addLayout(fila_codigo)
        self.etiqueta_cliente = etiqueta("", None)
        cc.addWidget(self.etiqueta_cliente)
        self.tabla_cliente = tabla(self.COLUMNAS_CLIENTE)
        self.tabla_cliente.setSortingEnabled(False)
        # Que se vean varios pagos aunque la pantalla sea pequeña (antes quedaba de una
        # fila y no se alcanzaba a leer; si no cabe, la pantalla se desplaza).
        alto_fila = self.tabla_cliente.verticalHeader().defaultSectionSize()
        self.tabla_cliente.setMinimumHeight(
            self.tabla_cliente.horizontalHeader().sizeHint().height() + 6 * alto_fila + 4)
        cc.addWidget(self.tabla_cliente, 1)
        fila_marcar = QHBoxLayout()
        self.boton_marcar_todos = boton("Marcar todos")
        self.boton_desmarcar = boton("Desmarcar todos")
        fila_marcar.addWidget(self.boton_marcar_todos)
        fila_marcar.addWidget(self.boton_desmarcar)
        fila_marcar.addStretch()
        cc.addLayout(fila_marcar)
        f3 = QFormLayout()
        self.campo_motivo_cliente = QLineEdit()
        self.campo_motivo_cliente.setMaxLength(200)
        self.campo_motivo_cliente.setPlaceholderText("Por ejemplo: pago registrado dos veces")
        f3.addRow("Motivo", self.campo_motivo_cliente)
        cc.addLayout(f3)
        fila_borrar = QHBoxLayout()
        self.boton_borrar_cliente = boton("Borrar pagos marcados…")
        self.boton_borrar_cliente.setEnabled(False)
        fila_borrar.addWidget(self.boton_borrar_cliente)
        fila_borrar.addStretch()
        cc.addLayout(fila_borrar)
        self.modos.addTab(por_cliente, "De un cliente")
        self._cliente_id: int | None = None

        fila_clave = QHBoxLayout()
        self.boton_cambiar_clave = boton("Cambiar clave de seguridad")
        self.boton_salir = boton("Cerrar apartado")
        fila_clave.addStretch()
        fila_clave.addWidget(self.boton_cambiar_clave)
        fila_clave.addWidget(self.boton_salir)
        c2.addLayout(fila_clave)
        self.resultado = etiqueta("", "mensajeExito")
        c2.addWidget(self.resultado)
        self.paginas.addWidget(trabajo)

        self.error = etiqueta("", "mensajeError")
        capa.addWidget(self.error)
        self.boton_crear.clicked.connect(self.crear_clave)
        self.campo_confirmar.returnPressed.connect(self.crear_clave)
        self.boton_entrar.clicked.connect(self.entrar)
        self.campo_clave.returnPressed.connect(self.entrar)
        self.boton_vista.clicked.connect(self.ver_vista)
        self.boton_borrar.clicked.connect(self.borrar)
        self.boton_salir.clicked.connect(self.bloquear)
        self.boton_cambiar_clave.clicked.connect(self._ir_a_cambiar_clave)
        self.campo_corte.dateChanged.connect(lambda *_: self.boton_borrar.setEnabled(False))
        self.boton_buscar_cliente.clicked.connect(self.buscar_cliente)
        self.campo_codigo_cliente.returnPressed.connect(self.buscar_cliente)
        self.boton_marcar_todos.clicked.connect(lambda: self._marcar_todos(True))
        self.boton_desmarcar.clicked.connect(lambda: self._marcar_todos(False))
        self.boton_borrar_cliente.clicked.connect(self.borrar_cliente)
        self.bloquear()

    def _ayer(self) -> date:
        return self._servicios.pagos.hoy() - timedelta(days=1)

    # --- estados ----------------------------------------------------------------------
    def bloquear(self) -> None:
        self._clave = None
        for c in (self.campo_clave, self.campo_clave_admin, self.campo_nueva,
                  self.campo_confirmar):
            c.clear()
        self.vista.clear()
        self.resultado.clear()
        self.error.clear()
        self.boton_borrar.setEnabled(False)
        self._limpiar_cliente()
        self.campo_codigo_cliente.clear()
        self.campo_motivo_cliente.clear()
        try:
            tiene = self._servicios.depuracion.tiene_clave(self._actual)
        except ErrorNegocio as e:
            self.error.setText(str(e))
            return
        self._cambiando = False
        self.campo_clave_admin.setPlaceholderText("su contraseña de inicio de sesión")
        self.paginas.setCurrentIndex(1 if tiene else 0)

    def hideEvent(self, evento) -> None:  # noqa: N802 (nombre de Qt)
        # Al salir de la pestaña o del módulo, se vuelve a pedir la clave.
        super().hideEvent(evento)
        if self._clave is not None:
            self.bloquear()

    def _ir_a_cambiar_clave(self) -> None:
        self._cambiando = True
        self.campo_clave_admin.setPlaceholderText("clave de seguridad actual")
        self.paginas.setCurrentIndex(0)

    @property
    def abierto(self) -> bool:
        return self._clave is not None and self.paginas.currentIndex() == 2

    # --- acciones ---------------------------------------------------------------------
    def crear_clave(self) -> None:
        self.error.clear()
        try:
            self._servicios.depuracion.configurar_clave(
                self._actual, self.campo_clave_admin.text(), self.campo_nueva.text(),
                self.campo_confirmar.text())
        except ErrorNegocio as e:
            self.error.setText(str(e))
            return
        self.bloquear()
        self.resultado.setText("Clave de seguridad guardada.")

    def entrar(self) -> None:
        self.error.clear()
        clave = self.campo_clave.text()
        try:
            self._servicios.depuracion.comprobar_clave(self._actual, clave)
        except ErrorNegocio as e:
            self.campo_clave.clear()
            self.error.setText(str(e))
            return
        self._clave = clave
        self.campo_clave.clear()
        self.resultado.clear()
        # Siempre empieza en ayer, aunque el programa lleve varios días abierto.
        ayer = self._ayer()
        self.campo_corte.setDate(QDate(ayer.year, ayer.month, ayer.day))
        self.paginas.setCurrentIndex(2)

    def ver_vista(self):
        self.error.clear()
        try:
            v = self._servicios.depuracion.vista_previa(
                self._actual, self._clave or "", leer_fecha(self.campo_corte))
        except ErrorNegocio as e:
            self.error.setText(str(e))
            return None
        if not v.pagos:
            self.vista.setText(f"No hay pagos para borrar hasta el {fecha(v.corte)}.")
            self.boton_borrar.setEnabled(False)
            return v
        periodo = ""
        if v.primer_pago and v.ultimo_pago:
            periodo = (f" (del {fecha_hora_local(v.primer_pago)[:10]} al "
                       f"{fecha_hora_local(v.ultimo_pago)[:10]})")
        anulados = f" (incluye {v.anulados} anulados)" if v.anulados else ""
        texto = (f"Se borrarían {v.pagos} pagos{periodo} por {pesos(v.monto_validos)}{anulados} "
                 f"y {v.membresias} membresías antiguas ya terminadas.\n"
                 "El vencimiento de los clientes no cambia.")
        self.vista.setText(texto)
        self.boton_borrar.setEnabled(True)
        return v

    def borrar(self):
        v = self.ver_vista()
        if not v or not v.pagos:
            return None
        if not self.campo_motivo.text().strip():
            self.error.setText("Escriba el motivo de la depuración.")
            return None
        if not self._confirmar(
            self, "Borrar pagos",
            f"Se borrarán {v.pagos} pagos hasta el {fecha(v.corte)}. El vencimiento de los "
            "clientes no cambia, pero esos pagos ya no saldrán en el historial, la caja ni los "
            "reportes. Antes se hará una copia de seguridad y un Excel. Esta acción no se puede deshacer desde el sistema "
            "(solo restaurando la copia). ¿Continuar?",
        ):
            return None
        try:
            r = self._servicios.depuracion.depurar(
                self._actual, self._clave or "", v.corte, self.campo_motivo.text())
        except ErrorNegocio as e:
            self.error.setText(str(e))
            return None
        self.boton_borrar.setEnabled(False)
        self.vista.clear()
        self.campo_motivo.clear()
        self.resultado.setText(
            f"Listo: se borraron {r.vista.pagos} pagos. El detalle quedó en {r.excel} y la copia "
            f"de seguridad en {r.copia_seguridad or 'la carpeta de copias'}.")
        return r

    # --- pagos de un cliente ----------------------------------------------------------
    def _limpiar_cliente(self) -> None:
        self._cliente_id = None
        self.etiqueta_cliente.clear()
        self.tabla_cliente.setRowCount(0)
        self.boton_borrar_cliente.setEnabled(False)

    def buscar_cliente(self) -> None:
        self.error.clear()
        self.resultado.clear()
        try:
            lista = self._servicios.depuracion.pagos_cliente(
                self._actual, self._clave or "", self.campo_codigo_cliente.text())
        except ErrorNegocio as e:
            self._limpiar_cliente()
            self.error.setText(str(e))
            return
        self._mostrar_pagos(lista)

    def _mostrar_pagos(self, lista) -> None:
        self._cliente_id = lista.cliente_id
        t = self.tabla_cliente
        t.setRowCount(0)
        t.setRowCount(len(lista.pagos))
        for i, p in enumerate(lista.pagos):
            marca = QTableWidgetItem("")
            marca.setData(Qt.ItemDataRole.UserRole, p.id)
            if p.borrable:
                marca.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                marca.setCheckState(Qt.CheckState.Unchecked)
            else:
                marca.setFlags(Qt.ItemFlag.NoItemFlags)
            estado = "Anulado" if p.anulado else "Válido"
            if not p.borrable:
                estado += " · de hoy: se anula, no se borra"
            valores = [fecha_hora_local(p.fecha_hora), p.recibo, p.concepto, p.detalle,
                       p.metodo, pesos(p.monto), estado]
            t.setItem(i, 0, marca)
            for j, v in enumerate(valores, start=1):
                t.setItem(i, j, celda(v))
        n = len(lista.pagos)
        self.etiqueta_cliente.setText(
            f"{lista.codigo} · {lista.nombre}: " + (f"{n} pagos." if n else "no tiene pagos."))
        self.boton_borrar_cliente.setEnabled(any(p.borrable for p in lista.pagos))

    def _marcar_todos(self, marcar: bool) -> None:
        estado = Qt.CheckState.Checked if marcar else Qt.CheckState.Unchecked
        for i in range(self.tabla_cliente.rowCount()):
            item = self.tabla_cliente.item(i, 0)
            if item.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                item.setCheckState(estado)

    def marcados(self) -> list[int]:
        ids = []
        for i in range(self.tabla_cliente.rowCount()):
            item = self.tabla_cliente.item(i, 0)
            if item.checkState() == Qt.CheckState.Checked:
                ids.append(item.data(Qt.ItemDataRole.UserRole))
        return ids

    def borrar_cliente(self):
        self.error.clear()
        self.resultado.clear()
        if self._cliente_id is None:
            self.error.setText("Primero busque el cliente por su código.")
            return None
        if not self.campo_motivo_cliente.text().strip():
            self.error.setText("Escriba el motivo para borrar los pagos.")
            return None
        dep = self._servicios.depuracion
        try:
            v = dep.vista_previa_cliente(self._actual, self._clave or "", self._cliente_id,
                                         self.marcados())
        except ErrorNegocio as e:
            self.error.setText(str(e))
            return None
        texto = f"Se borrarán {v.pagos} pagos de {v.nombre} ({v.codigo})"
        texto += f" por {pesos(v.monto_validos)}" if v.monto_validos else ""
        texto += "."
        if v.agregados:
            texto += (f"\nSe incluyen {v.agregados} pagos más porque son de la misma "
                      "mensualidad que los marcados.")
        if v.membresias:
            texto += f"\nTambién se borran {v.membresias} mensualidades."
            if v.vence_antes != v.vence_despues:
                nuevo = (f"el {fecha(v.vence_despues)}" if v.vence_despues
                         else "sin membresía")
                texto += f" Su vencimiento pasa del {fecha(v.vence_antes)} a {nuevo}."
        texto += ("\nAntes se hará una copia de seguridad y un Excel. Esta acción no se "
                  "puede deshacer desde el sistema (solo restaurando la copia). ¿Continuar?")
        if not self._confirmar(self, "Borrar pagos del cliente", texto):
            return None
        try:
            r = dep.borrar_pagos_cliente(self._actual, self._clave or "", self._cliente_id,
                                         self.marcados(), self.campo_motivo_cliente.text())
        except ErrorNegocio as e:
            self.error.setText(str(e))
            return None
        self.campo_motivo_cliente.clear()
        try:
            self._mostrar_pagos(dep.pagos_cliente(self._actual, self._clave or "",
                                                  r.vista.codigo))
        except ErrorNegocio:
            self._limpiar_cliente()
        self.resultado.setText(
            f"Listo: se borraron {r.vista.pagos} pagos de {r.vista.nombre}. El detalle quedó "
            f"en {r.excel} y la copia de seguridad en "
            f"{r.copia_seguridad or 'la carpeta de copias'}.")
        return r


def _envolver(caja: QWidget) -> QWidget:
    contenedor = QWidget()
    capa = QVBoxLayout(contenedor)
    capa.addWidget(caja)
    capa.addStretch()
    return contenedor
