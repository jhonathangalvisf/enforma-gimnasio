"""Ventana principal: barra superior (búsqueda Ctrl+K, usuario, cerrar sesión),
navegación lateral y área de pantallas. Controla el cierre por inactividad."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QVBoxLayout, QWidget,
)

from gimnasio.version import version_visible
from gimnasio.servicios.contenedor import Servicios
from gimnasio.servicios.permisos import Permiso, UsuarioActual
from gimnasio.servicios.sesion import ControlInactividad
from gimnasio.servicios.errores import ErrorNegocio
from gimnasio.ui.cliente_ficha import DialogoFicha
from gimnasio.ui.clientes import (
    DialogoElegirCliente, PantallaClientes, PantallaConsultaClientes,
)
from gimnasio.ui.comunes import (
    PilaPantallas, actualizar_fechas_de_hoy, ajustar_a_pantalla, boton, etiqueta, mostrar_error,
)
from gimnasio.ui.configuracion import PantallaConfiguracion
from gimnasio.ui.dialogos import DialogoCambiarClave
from gimnasio.ui.asistencia import PantallaAsistencia
from gimnasio.ui.ayuda import DialogoAyuda, PantallaAyuda, tema_para
from gimnasio.ui.backups import PantallaBackups, textos_aviso
from gimnasio.ui.casilleros import PantallaCasilleros
from gimnasio.ui.invitados import PantallaInvitados
from gimnasio.ui.pagos import PantallaPagos
from gimnasio.ui.recepcion import PantallaRecepcion
from gimnasio.ui.reportes import PantallaReportes

INTERVALO_REVISION_MS = 15_000
INTERVALO_AVISO_BACKUP_MS = 10 * 60_000
INTERVALO_REVISION_DIA_MS = 60_000


@dataclass(frozen=True)
class Modulo:
    clave: str
    titulo: str
    permiso: Permiso
    descripcion: str
    fase: int | None = None  # fase en la que se construye (None = ya disponible)


MODULOS: tuple[Modulo, ...] = (
    Modulo("recepcion", "Recepción", Permiso.REGISTRAR_ASISTENCIA,
           "Ingreso de clientes con el código o el lector: tarjeta verde, amarilla o roja."),
    Modulo("clientes", "Clientes", Permiso.VER_CLIENTES,
           "Registro, consulta y modificación de clientes con búsqueda instantánea."),
    Modulo("asistencia", "Asistencia", Permiso.REGISTRAR_ASISTENCIA,
           "Registro por código, historial y reportes de un cliente."),
    Modulo("casilleros", "Casilleros", Permiso.ASIGNAR_CASILLERO,
           "Asignación, renovación, liberación e historial de casilleros."),
    Modulo("invitados", "Invitados", Permiso.REGISTRAR_INVITADOS,
           "Registro de invitados y conteo de visitas."),
    Modulo("pagos", "Pagos", Permiso.REGISTRAR_PAGOS,
           "Membresías, pagos, recibos y cierre de caja."),
    Modulo("reportes", "Reportes", Permiso.REPORTES_BASICOS,
           "Reportes con filtros, exportación a Excel y PDF."),
    Modulo("configuracion", "Configuración", Permiso.CONFIGURACION,
           "Parámetros, usuarios, planes y auditoría."),
    Modulo("backups", "Copias de seguridad", Permiso.BACKUPS,
           "Copias cifradas, disco externo, restauración y contraseña de las copias."),
    Modulo("ayuda", "Ayuda", Permiso.AYUDA,
           "Explicación de cada módulo en lenguaje sencillo (F1)."),
)


class PantallaProximamente(QWidget):
    def __init__(self, modulo: Modulo):
        super().__init__()
        capa = QVBoxLayout(self)
        capa.setContentsMargins(24, 20, 24, 20)
        capa.addWidget(etiqueta(modulo.titulo, "tituloPantalla"))
        capa.addWidget(etiqueta(modulo.descripcion, "textoSuave"))
        tarjeta = QWidget()
        tarjeta.setObjectName("tarjeta")
        interior = QVBoxLayout(tarjeta)
        interior.setContentsMargins(24, 24, 24, 24)
        interior.addWidget(etiqueta(f"Este módulo se construye en la Fase {modulo.fase}."))
        capa.addSpacing(12)
        capa.addWidget(tarjeta)
        capa.addStretch()


class FiltroActividad(QObject):
    """Cualquier tecla, clic o rueda del ratón en la aplicación cuenta como actividad."""

    EVENTOS = {QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.Wheel}

    def __init__(self, control: ControlInactividad):
        super().__init__()
        self._control = control

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802 (nombre de Qt)
        if evento.type() in self.EVENTOS:
            self._control.registrar_actividad()
        return False


class FiltroTeclaAyuda(QObject):
    """F1 en cualquier ventana de la aplicación (también en diálogos modales, donde un
    QShortcut de la ventana principal no llega) abre la ayuda del módulo activo."""

    def __init__(self, ventana: "VentanaPrincipal"):
        super().__init__()
        self._ventana = ventana

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802 (nombre de Qt)
        if (evento.type() == QEvent.Type.KeyPress and evento.key() == Qt.Key.Key_F1
                and evento.modifiers() == Qt.KeyboardModifier.NoModifier):
            self._ventana.abrir_ayuda()
            return True
        return False


class VentanaPrincipal(QMainWindow):
    # True si el cierre fue por inactividad.
    sesion_cerrada = Signal(bool)
    salir = Signal()

    def __init__(self, servicios: Servicios, actual: UsuarioActual):
        super().__init__()
        self._servicios = servicios
        self.actual = actual
        self._cerrando_sesion = False
        nombre = servicios.configuracion.obtener("gimnasio_nombre") or "Enforma"
        self.setWindowTitle(f"{nombre} — Gestión del gimnasio")
        self.resize(1280, 800)
        ajustar_a_pantalla(self)  # en pantallas pequeñas no queda más grande que la pantalla

        central = QWidget()
        capa = QVBoxLayout(central)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(0)
        self._pantalla_completa = False
        self.barra_superior = self._crear_barra_superior(nombre)
        capa.addWidget(self.barra_superior)
        self.aviso_backup = self._crear_aviso_backup()
        capa.addWidget(self.aviso_backup)
        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(0)
        self.navegacion = QListWidget()
        self.navegacion.setObjectName("navegacion")
        self.navegacion.setFixedWidth(210)
        self.pantallas = PilaPantallas()
        cuerpo.addWidget(self.navegacion)
        cuerpo.addWidget(self.pantallas, 1)
        capa.addLayout(cuerpo, 1)
        self.setCentralWidget(central)

        self.pantalla_clientes: PantallaClientes | None = None
        self.pantalla_pagos: PantallaPagos | None = None
        self.pantalla_recepcion: PantallaRecepcion | None = None
        self.pantalla_asistencia: PantallaAsistencia | None = None
        self.pantalla_casilleros: PantallaCasilleros | None = None
        self.pantalla_invitados: PantallaInvitados | None = None
        self.ficha_abierta: DialogoFicha | None = None
        self.pantalla_ayuda: PantallaAyuda | None = None
        self.ventana_ayuda: DialogoAyuda | None = None
        self.pantalla_backups: PantallaBackups | None = None
        self.aviso_cierre = ""  # mensaje para el inicio de sesión (p. ej. tras restaurar)
        self._indices: dict[str, int] = {}
        for modulo in MODULOS:
            if not actual.puede(modulo.permiso):
                continue  # los servicios igual validan el permiso
            pantalla = self._crear_pantalla(modulo)
            self._indices[modulo.clave] = self.pantallas.agregar(pantalla)
            item = QListWidgetItem(modulo.titulo)
            item.setData(Qt.ItemDataRole.UserRole, modulo.clave)
            self.navegacion.addItem(item)
        self.navegacion.currentRowChanged.connect(self.pantallas.setCurrentIndex)
        self.navegacion.currentRowChanged.connect(self._al_cambiar_modulo)
        self.navegacion.setCurrentRow(0)
        self.statusBar().showMessage(f"Bienvenido, {actual.nombre_completo}.", 5000)
        self.etiqueta_version = QLabel(f"Enforma {version_visible()}")
        self.etiqueta_version.setObjectName("textoSuave")
        self.statusBar().addPermanentWidget(self.etiqueta_version)

        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.enfocar_busqueda)

        minutos = servicios.configuracion.obtener("minutos_inactividad")
        self.control_inactividad = ControlInactividad(minutos)
        self._filtro = FiltroActividad(self.control_inactividad)
        QApplication.instance().installEventFilter(self._filtro)
        self._filtro_ayuda = FiltroTeclaAyuda(self)
        QApplication.instance().installEventFilter(self._filtro_ayuda)
        self._temporizador = QTimer(self)
        self._temporizador.setInterval(INTERVALO_REVISION_MS)
        self._temporizador.timeout.connect(self.revisar_inactividad)
        self._temporizador.start()
        self.actualizar_aviso_backup()
        self._temporizador_aviso = QTimer(self)
        self._temporizador_aviso.setInterval(INTERVALO_AVISO_BACKUP_MS)
        self._temporizador_aviso.timeout.connect(self.actualizar_aviso_backup)
        self._temporizador_aviso.start()
        # El programa puede quedar abierto de un día para otro: a la medianoche (o al
        # despertar el computador) las fechas de «hoy» pasan al nuevo día.
        self._hoy = servicios.clientes.hoy()
        self._temporizador_dia = QTimer(self)
        self._temporizador_dia.setInterval(INTERVALO_REVISION_DIA_MS)
        self._temporizador_dia.timeout.connect(self.revisar_cambio_de_dia)
        self._temporizador_dia.start()

    # --- construcción -------------------------------------------------------
    def _crear_barra_superior(self, nombre: str) -> QWidget:
        barra = QWidget()
        barra.setObjectName("barraSuperior")
        capa = QHBoxLayout(barra)
        capa.setContentsMargins(18, 10, 18, 10)
        capa.addWidget(etiqueta(nombre, "tituloApp"))
        capa.addSpacing(24)
        self.busqueda = QLineEdit()
        self.busqueda.setObjectName("busquedaGlobal")
        self.busqueda.setPlaceholderText("Buscar cliente por código, nombre, documento, teléfono o correo  (Ctrl+K)")
        self.busqueda.returnPressed.connect(self.buscar)
        # Mínimos explícitos: en pantallas angostas la barra se encoge en vez de empujar
        # la ventana más allá del borde (el texto largo se ve completo al pasar el ratón).
        self.busqueda.setMinimumWidth(150)
        capa.addWidget(self.busqueda, 1)
        capa.addSpacing(24)
        self.etiqueta_usuario = etiqueta(
            f"{self.actual.nombre_completo} · {self.actual.nombre_rol}", "usuarioActual"
        )
        self.etiqueta_usuario.setWordWrap(True)  # en pantallas angostas baja de renglón
        self.etiqueta_usuario.setMinimumWidth(60)
        self.etiqueta_usuario.setToolTip(self.etiqueta_usuario.text())
        capa.addWidget(self.etiqueta_usuario)
        self.boton_clave = boton("Cambiar contraseña")
        self.boton_cerrar = boton("Cerrar sesión")
        self.boton_clave.clicked.connect(self.cambiar_clave)
        self.boton_cerrar.clicked.connect(lambda: self.cerrar_sesion(False))
        capa.addWidget(self.boton_clave)
        capa.addWidget(self.boton_cerrar)
        return barra

    def _crear_aviso_backup(self) -> QWidget:
        """Barra amarilla bajo la barra superior: copia vieja, falta contraseña, disco
        desconectado o recordatorio semanal. No toma el foco (Recepción sigue lista)."""
        aviso = QWidget()
        aviso.setObjectName("avisoBackup")
        capa = QHBoxLayout(aviso)
        capa.setContentsMargins(18, 8, 18, 8)
        self.texto_aviso_backup = QLabel()
        self.texto_aviso_backup.setWordWrap(True)
        capa.addWidget(self.texto_aviso_backup, 1)
        self.boton_aviso_backup = boton("Ir a Copias de seguridad")
        self.boton_aviso_backup.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.boton_aviso_backup.clicked.connect(lambda: self.ir_a("backups"))
        self.boton_aviso_backup.setVisible(self.actual.puede(Permiso.BACKUPS))
        capa.addWidget(self.boton_aviso_backup)
        aviso.hide()
        return aviso

    def actualizar_aviso_backup(self) -> list[str]:
        try:
            estado = self._servicios.backups.estado(self.actual)
        except Exception:  # noqa: BLE001 - el aviso nunca debe impedir trabajar
            return []
        avisos = textos_aviso(estado, self.actual.puede(Permiso.BACKUPS))
        self.texto_aviso_backup.setText("\n".join(f"⚠ {a}" for a in avisos))
        self.aviso_backup.setVisible(bool(avisos) and not self._pantalla_completa)
        return avisos

    def _crear_pantalla(self, modulo: Modulo) -> QWidget:
        if modulo.clave == "configuracion":
            return PantallaConfiguracion(self._servicios, self.actual)
        if modulo.clave == "clientes" and not self.actual.puede(Permiso.REGISTRAR_CLIENTES):
            # Colaborador: consulta de un cliente a la vez, sin la lista completa ni la clave.
            consulta = PantallaConsultaClientes(self._servicios, self.actual)
            consulta.abrir_ficha.connect(self.abrir_ficha)
            return consulta
        if modulo.clave == "clientes":
            self.pantalla_clientes = PantallaClientes(self._servicios, self.actual)
            self.pantalla_clientes.abrir_ficha.connect(self.abrir_ficha)
            return self.pantalla_clientes
        if modulo.clave == "pagos":
            self.pantalla_pagos = PantallaPagos(self._servicios, self.actual)
            return self.pantalla_pagos
        if modulo.clave == "recepcion":
            self.pantalla_recepcion = PantallaRecepcion(self._servicios, self.actual)
            self.pantalla_recepcion.abrir_ficha.connect(self.abrir_ficha)
            self.pantalla_recepcion.pantalla_completa.connect(self.alternar_pantalla_completa)
            return self.pantalla_recepcion
        if modulo.clave == "asistencia":
            self.pantalla_asistencia = PantallaAsistencia(self._servicios, self.actual)
            self.pantalla_asistencia.abrir_ficha.connect(self.abrir_ficha)
            return self.pantalla_asistencia
        if modulo.clave == "casilleros":
            self.pantalla_casilleros = PantallaCasilleros(self._servicios, self.actual)
            self.pantalla_casilleros.abrir_ficha.connect(self.abrir_ficha)
            return self.pantalla_casilleros
        if modulo.clave == "invitados":
            self.pantalla_invitados = PantallaInvitados(self._servicios, self.actual)
            return self.pantalla_invitados
        if modulo.clave == "reportes":
            self.pantalla_reportes = PantallaReportes(self._servicios, self.actual)
            return self.pantalla_reportes
        if modulo.clave == "backups":
            self.pantalla_backups = PantallaBackups(self._servicios, self.actual)
            self.pantalla_backups.estado_cambiado.connect(self.actualizar_aviso_backup)
            self.pantalla_backups.restaurado.connect(self.terminar_por_restauracion)
            return self.pantalla_backups
        if modulo.clave == "ayuda":
            self.pantalla_ayuda = PantallaAyuda(self._servicios, self.actual)
            return self.pantalla_ayuda
        return PantallaProximamente(modulo)

    # --- acciones -----------------------------------------------------------
    def modulos_visibles(self) -> list[str]:
        return list(self._indices)

    def ir_a(self, clave: str) -> None:
        if clave in self._indices:
            self.navegacion.setCurrentRow(self._indices[clave])

    def modulo_actual(self) -> str | None:
        item = self.navegacion.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def changeEvent(self, evento: QEvent) -> None:  # noqa: N802 (nombre de Qt)
        # Al volver a la ventana (también al abrir Enforma otra vez estando ya abierto,
        # que solo trae al frente esta ventana) se revisa si ya es otro día.
        if evento.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self.revisar_cambio_de_dia()
        super().changeEvent(evento)

    def revisar_cambio_de_dia(self) -> bool:
        """Si cambió el día desde la última revisión, pone la fecha nueva en los campos
        que mostraban «hoy» y refresca la lista de Recepción."""
        if not hasattr(self, "_hoy"):
            return False  # todavía se está armando la ventana
        hoy = self._servicios.clientes.hoy()
        if hoy == self._hoy:
            return False
        anterior, self._hoy = self._hoy, hoy
        actualizar_fechas_de_hoy(self.pantallas, anterior, hoy)
        if self.pantalla_recepcion:
            self.pantalla_recepcion.actualizar_lista()
        return True

    def _al_cambiar_modulo(self, _fila: int) -> None:
        self.revisar_cambio_de_dia()
        if self.modulo_actual() == "recepcion" and self.pantalla_recepcion:
            self.pantalla_recepcion.enfocar()
        elif self._pantalla_completa:
            self.alternar_pantalla_completa()  # fuera de Recepción se ve todo de nuevo

    def alternar_pantalla_completa(self) -> None:
        """F11 en Recepción: oculta la barra y el menú y usa toda la pantalla."""
        self._pantalla_completa = not self._pantalla_completa
        self.barra_superior.setVisible(not self._pantalla_completa)
        self.navegacion.setVisible(not self._pantalla_completa)
        self.statusBar().setVisible(not self._pantalla_completa)
        if self._pantalla_completa:
            self.aviso_backup.hide()
        else:
            self.actualizar_aviso_backup()
        if self._pantalla_completa:
            self.showFullScreen()
        else:
            self.showMaximized()
        if self.pantalla_recepcion:
            self.pantalla_recepcion.enfocar()

    def enfocar_busqueda(self) -> None:
        self.busqueda.setFocus()
        self.busqueda.selectAll()

    def buscar(self) -> int | None:
        """Búsqueda global: un resultado abre la ficha; varios muestran la lista."""
        texto = self.busqueda.text().strip()
        if not texto:
            return None
        if not self.clave_para_buscar():
            return None
        try:
            filas = self._servicios.clientes.buscar_rapido(self.actual, texto)
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return None
        if not filas:
            self.statusBar().showMessage(f"No se encontró ningún cliente con «{texto}».", 5000)
            return None
        cliente_id = filas[0].id
        if len(filas) > 1:
            dialogo = DialogoElegirCliente(filas, texto, padre=self)
            if not dialogo.exec():
                return None
            cliente_id = dialogo.cliente_id
        self.busqueda.clear()
        self.abrir_ficha(cliente_id)
        return cliente_id

    def clave_para_buscar(self) -> bool:
        """La búsqueda de la barra superior muestra datos de clientes desde cualquier
        pantalla: pide la clave de un administrador cada vez, como el módulo Clientes
        (salvo si ya se está dentro de Clientes con la clave puesta). El colaborador
        consulta clientes sin clave: su ficha es de solo lectura y sin pagos."""
        if not self.actual.puede(Permiso.REGISTRAR_CLIENTES):
            return True
        from gimnasio.servicios.autorizaciones import PARA_MODULO_CLIENTES
        from gimnasio.ui.autorizacion import pedir_clave_siempre

        if (self.modulo_actual() == "clientes" and self.pantalla_clientes is not None
                and self.pantalla_clientes.desbloqueado):
            return True
        ok, autorizacion = pedir_clave_siempre(self, self._servicios, self.actual,
                                               PARA_MODULO_CLIENTES)
        # Solo sirve para esta búsqueda.
        self._servicios.autorizaciones.revocar(autorizacion)
        return ok

    def abrir_ficha(self, cliente_id: int) -> None:
        try:
            dialogo = DialogoFicha(self._servicios, self.actual, cliente_id, padre=self)
        except ErrorNegocio as e:
            mostrar_error(self, e)
            return
        if (self.modulo_actual() == "clientes" and self.pantalla_clientes is not None
                and self.pantalla_clientes.desbloqueado):
            dialogo.autorizacion_clientes = self.pantalla_clientes.autorizacion
        self.ficha_abierta = dialogo
        dialogo.exec()
        self.ficha_abierta = None
        if dialogo.cambio and getattr(self, "pantalla_clientes", None):
            self.pantalla_clientes.recargar()
        if dialogo.cambio and getattr(self, "pantalla_pagos", None):
            self.pantalla_pagos.actualizar()
        if dialogo.cambio and getattr(self, "pantalla_casilleros", None):
            self.pantalla_casilleros.actualizar()
        if self.modulo_actual() == "recepcion" and self.pantalla_recepcion:
            self.pantalla_recepcion.actualizar_lista()
            self.pantalla_recepcion.enfocar()

    # --- ayuda (F1) -----------------------------------------------------------
    def tema_ayuda(self) -> str | None:
        """Tema del módulo que se está viendo (algunas pantallas eligen según la pestaña)."""
        pantalla = self.pantallas.currentWidget()
        if pantalla is not None and pantalla is not self:
            tema = tema_para(pantalla, subir=False)
            if tema:
                return tema
        return self.modulo_actual()

    def abrir_ayuda(self, tema: str | None = None) -> DialogoAyuda:
        """Abre (o reutiliza) la ventana de ayuda con el tema de donde se presionó F1.
        Si hay un diálogo modal abierto, la ayuda se abre encima de él para poder usarla."""
        activa = QApplication.activeModalWidget() or QApplication.activeWindow()
        if self.ventana_ayuda is not None and activa is self.ventana_ayuda:
            self.ventana_ayuda.visor.buscador.setFocus()  # F1 dentro de la ayuda: a buscar
            return self.ventana_ayuda
        padre = QApplication.activeModalWidget() or self
        if tema is None:
            tema = tema_para(activa) if activa is not None and activa is not self else None
            tema = tema or self.tema_ayuda()
        tema = self._servicios.ayuda.tema_contextual(self.actual, tema)
        if self.ventana_ayuda is not None and self.ventana_ayuda.parentWidget() is padre:
            self.ventana_ayuda.visor.mostrar(tema)
        else:
            if self.ventana_ayuda is not None:
                self.ventana_ayuda.close()
            self.ventana_ayuda = DialogoAyuda(self._servicios, self.actual, tema, padre)
            self.ventana_ayuda.destroyed.connect(self._al_cerrar_ayuda)
        self.ventana_ayuda.show()
        self.ventana_ayuda.raise_()
        self.ventana_ayuda.activateWindow()
        return self.ventana_ayuda

    def _al_cerrar_ayuda(self, *_args) -> None:
        self.ventana_ayuda = None
        if (QApplication.activeModalWidget() is None and self.modulo_actual() == "recepcion"
                and self.pantalla_recepcion):
            self.pantalla_recepcion.enfocar()  # el campo de código vuelve a quedar listo

    def cambiar_clave(self) -> None:
        dialogo = DialogoCambiarClave(self._servicios, self.actual, padre=self)
        if dialogo.exec():
            self.statusBar().showMessage("Contraseña cambiada.", 4000)

    def revisar_inactividad(self) -> None:
        if self.control_inactividad.vencido(en_recepcion=self.modulo_actual() == "recepcion"):
            self.cerrar_sesion(True)

    def cerrar_sesion(self, por_inactividad: bool) -> None:
        if self._cerrando_sesion:
            return
        self._cerrando_sesion = True
        self._detener()
        self._servicios.sesion.cerrar_sesion(self.actual, por_inactividad=por_inactividad)
        self.close()
        self.sesion_cerrada.emit(por_inactividad)

    def terminar_por_restauracion(self) -> None:
        """Tras restaurar, los datos (y quizá los usuarios) cambiaron: se vuelve al
        inicio de sesión sin registrar el cierre en la base nueva."""
        if self._cerrando_sesion:
            return
        self._cerrando_sesion = True
        self.aviso_cierre = "Se restauró una copia de seguridad. Inicie sesión de nuevo."
        self._detener()
        self.close()
        self.sesion_cerrada.emit(False)

    def _detener(self) -> None:
        self._temporizador.stop()
        self._temporizador_aviso.stop()
        app = QApplication.instance()
        if app:
            app.removeEventFilter(self._filtro)
            app.removeEventFilter(self._filtro_ayuda)
        if self.ventana_ayuda is not None:
            self.ventana_ayuda.close()

    def closeEvent(self, evento) -> None:  # noqa: N802 (nombre de Qt)
        if not self._cerrando_sesion:
            # Cerrar con la X equivale a cerrar sesión y salir.
            self._cerrando_sesion = True
            self._detener()
            self._servicios.sesion.cerrar_sesion(self.actual)
            self.salir.emit()
        evento.accept()
