"""Pestaña «Importar datos» de Configuración (solo administrador, Fase 10).

Trae los clientes, vigencias, asistencias, casilleros e invitados del programa
anterior (carpeta DB3 con archivos .DBF). Primero se prueba sin guardar y se revisa
el informe en Excel; después se importa de verdad, una sola vez.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QLineEdit, QPlainTextEdit, QVBoxLayout, QWidget,
)

from gimnasio.formato import fecha_hora_local
from gimnasio.servicios.contenedor import Servicios
from gimnasio.servicios.errores import ErrorNegocio
from gimnasio.servicios.importacion import (
    ResultadoComparacion, ResultadoImportacion, limpiar_ruta,
)
from gimnasio.servicios.permisos import UsuarioActual
from gimnasio.ui.comunes import boton, confirmar, etiqueta, mostrar_error

TEXTO_AYUDA = (
    "Pulse «Elegir carpeta…» y busque la carpeta DB3 del programa anterior (la que tiene "
    "ENCLIE.DBF), o pegue su ruta. La carpeta "
    "original no se modifica: se copia y se lee la copia.\n"
    "1. Pulse «Probar sin guardar» y revise el informe en Excel (hoja «Problemas»).\n"
    "2. Si todo está bien, pulse «Actualizar datos». Antes se hace una copia de "
    "seguridad. Se puede repetir cuantas veces quiera: la primera vez trae todo y las "
    "siguientes solo suman lo nuevo (clientes nuevos, vencimientos más largos, asistencias, "
    "casilleros e invitados). No borra ni cambia lo que ya está en este programa.\n"
    "3. Mientras usen los dos programas, copie de nuevo la carpeta DB3 y pulse «Comparar con "
    "el programa anterior» para revisar que los clientes, vencimientos y casilleros coincidan."
)


class PestanaImportacion(QWidget):
    def __init__(self, servicios: Servicios, actual: UsuarioActual):
        super().__init__()
        self._servicios, self._actual = servicios, actual
        self.resultado: ResultadoImportacion | None = None
        self.comparacion: ResultadoComparacion | None = None
        self._ruta_informe: Path | None = None
        capa = QVBoxLayout(self)
        capa.addWidget(etiqueta(TEXTO_AYUDA))
        # El botón va primero para que siempre se vea, aunque la ventana sea angosta.
        fila = QHBoxLayout()
        self.boton_elegir = boton("Elegir carpeta…")
        self.boton_elegir.clicked.connect(self.elegir_carpeta)
        self.campo_carpeta = QLineEdit()
        self.campo_carpeta.setPlaceholderText(
            "O pegue aquí la ruta de la carpeta DB3 (con o sin comillas)")
        # La ruta se limpia al pulsar Probar/Importar. No se conecta a editingFinished:
        # esa señal también se emite al destruir la ventana (pérdida de foco) y en
        # Windows hacía fallar el cierre del programa en las pruebas.
        fila.addWidget(self.boton_elegir)
        fila.addWidget(self.campo_carpeta, 1)
        capa.addLayout(fila)
        botones = QHBoxLayout()
        self.boton_probar = boton("Probar sin guardar", principal=True)
        self.boton_probar.clicked.connect(self.probar)
        self.boton_importar = boton("Actualizar datos")
        self.boton_importar.clicked.connect(self.importar)
        self.boton_comparar = boton("Comparar con el programa anterior")
        self.boton_comparar.setToolTip(
            "Revisa que los clientes del sistema nuevo coincidan con el programa anterior. "
            "No guarda nada.")
        self.boton_comparar.clicked.connect(self.comparar)
        self.boton_informe = boton("Abrir informe en Excel")
        self.boton_informe.clicked.connect(self.abrir_informe)
        self.boton_informe.setEnabled(False)
        for b in (self.boton_probar, self.boton_importar, self.boton_comparar,
                  self.boton_informe):
            botones.addWidget(b)
        botones.addStretch(1)
        capa.addLayout(botones)
        self.estado = etiqueta("")
        capa.addWidget(self.estado)
        self.resumen = QPlainTextEdit()
        self.resumen.setReadOnly(True)
        capa.addWidget(self.resumen, 1)
        self.actualizar_estado()

    def actualizar_estado(self) -> None:
        try:
            cuando = self._servicios.importacion.ya_importado(self._actual)
        except ErrorNegocio:
            cuando = None
        self.estado.setText(
            f"Última actualización desde el programa anterior: {fecha_hora_local(cuando)}."
            if cuando else "Aún no se han pasado los datos del programa anterior.")

    def elegir_carpeta(self) -> None:
        carpeta = QFileDialog.getExistingDirectory(
            self, "Carpeta DB3 del programa anterior", self.campo_carpeta.text())
        if carpeta:
            self.campo_carpeta.setText(carpeta)

    def _limpiar_campo(self) -> None:
        texto = self.campo_carpeta.text()
        if texto.strip():
            limpio = str(limpiar_ruta(texto))
            if limpio != texto:
                self.campo_carpeta.setText(limpio)

    def _carpeta(self) -> Path | None:
        self._limpiar_campo()
        texto = self.campo_carpeta.text().strip()
        if not texto:
            mostrar_error(self, ErrorNegocio("Pulse «Elegir carpeta…» y busque la carpeta DB3 "
                                             "del programa anterior."))
            return None
        return Path(texto)

    def probar(self) -> None:
        self._ejecutar(guardar=False)

    def importar(self) -> None:
        if self._carpeta() is None:
            return
        if not confirmar(
            self, "Actualizar datos",
            "Se van a guardar los clientes nuevos, vencimientos, asistencias, casilleros e "
            "invitados del programa anterior. No se borra ni se cambia nada de lo que ya "
            "está en este programa. Antes se hará una copia de seguridad. "
            "¿Ya revisó el informe de la prueba?",
        ):
            return
        self._ejecutar(guardar=True)

    def _ejecutar(self, guardar: bool) -> None:
        carpeta = self._carpeta()
        if carpeta is None:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.resultado = self._servicios.importacion.importar(
                self._actual, carpeta, guardar=guardar)
        except ErrorNegocio as e:
            QApplication.restoreOverrideCursor()
            mostrar_error(self, e)
            return
        QApplication.restoreOverrideCursor()
        texto = self.resultado.texto
        if self.resultado.ruta_informe:
            texto += f"\n\nInforme: {self.resultado.ruta_informe}"
        if self.resultado.ruta_backup:
            texto += f"\nCopia de seguridad previa: {self.resultado.ruta_backup}"
        self.resumen.setPlainText(texto)
        self._ruta_informe = self.resultado.ruta_informe
        self.boton_informe.setEnabled(self._ruta_informe is not None)
        self.actualizar_estado()

    def comparar(self) -> None:
        carpeta = self._carpeta()
        if carpeta is None:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.comparacion = self._servicios.importacion.comparar(self._actual, carpeta)
        except ErrorNegocio as e:
            QApplication.restoreOverrideCursor()
            mostrar_error(self, e)
            return
        QApplication.restoreOverrideCursor()
        r = self.comparacion
        conclusion = (
            "Todo coincide." if r.con_diferencias == 0 else
            f"Hay {r.con_diferencias} cliente(s) con diferencias: revise la hoja "
            "«Diferencias» del informe.")
        texto = f"Comparación con el programa anterior\n{conclusion}\n\n{r.texto}"
        if r.ruta_informe:
            texto += f"\n\nInforme: {r.ruta_informe}"
        self.resumen.setPlainText(texto)
        self._ruta_informe = r.ruta_informe
        self.boton_informe.setEnabled(self._ruta_informe is not None)

    def abrir_informe(self) -> None:
        if self._ruta_informe:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._ruta_informe)))
