"""Permisos por rol (sección 2 de la especificación).

Cada servicio llama a `exigir()` antes de actuar. Ocultar botones en la interfaz
es solo comodidad: la verificación real ocurre aquí.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from gimnasio.servicios.errores import ErrorPermiso

ROL_ADMIN = "admin"
ROL_RECEPCION = "recepcion"
ROL_COLABORADOR = "colaborador"  # entrenadores y personal de apoyo
ROLES = {ROL_ADMIN: "Administrador", ROL_RECEPCION: "Recepción",
         ROL_COLABORADOR: "Colaborador"}
DESCRIPCION_ROLES = {
    ROL_ADMIN: "Puede hacer todo.",
    ROL_RECEPCION: "Ingresos, casilleros, invitados y clientes. Para inscribir, renovar o "
                   "cobrar necesita la clave de un administrador cada vez.",
    ROL_COLABORADOR: "Solo registra asistencias e invitados, y consulta clientes y casilleros. "
                     "No puede cobrar, renovar, inscribir, modificar datos ni ver pagos.",
}


class Permiso(str, Enum):
    REGISTRAR_ASISTENCIA = "registrar_asistencia"
    VER_CLIENTES = "ver_clientes"
    REGISTRAR_CLIENTES = "registrar_clientes"
    MODIFICAR_CONTACTO_CLIENTE = "modificar_contacto_cliente"
    MODIFICAR_CLIENTE_COMPLETO = "modificar_cliente_completo"
    ACTIVAR_CLIENTES = "activar_clientes"
    REGISTRAR_PAGOS = "registrar_pagos"
    ANULAR_PAGOS = "anular_pagos"  # también anular membresías
    APLICAR_DESCUENTOS = "aplicar_descuentos"  # precio pactado distinto al del plan
    CIERRE_CAJA_GENERAL = "cierre_caja_general"
    DEPURAR_PAGOS = "depurar_pagos"  # borrar pagos antiguos (además pide clave propia)  # ver la caja de todos y de cualquier día
    ELIMINAR_ASISTENCIA_DEL_DIA = "eliminar_asistencia_del_dia"
    ELIMINAR_ASISTENCIA_CUALQUIERA = "eliminar_asistencia_cualquiera"
    GESTIONAR_ALERTAS = "gestionar_alertas"  # crear y resolver alertas manuales
    VER_CASILLEROS = "ver_casilleros"  # consultar la lista y el historial
    ASIGNAR_CASILLERO = "asignar_casillero"
    LIBERAR_CASILLERO = "liberar_casillero"
    REGISTRAR_INVITADOS = "registrar_invitados"
    REPORTES_BASICOS = "reportes_basicos"
    REPORTES_TODOS = "reportes_todos"
    ADMINISTRAR_CATALOGOS = "administrar_catalogos"  # planes, precios, casilleros
    CONFIGURACION = "configuracion"
    USUARIOS = "usuarios"
    AUDITORIA = "auditoria"
    BACKUPS = "backups"
    IMPORTAR_DATOS = "importar_datos"  # traer los datos del programa anterior
    AYUDA = "ayuda"


_RECEPCION = frozenset({
    Permiso.REGISTRAR_ASISTENCIA,
    Permiso.VER_CLIENTES,
    Permiso.REGISTRAR_CLIENTES,
    Permiso.MODIFICAR_CONTACTO_CLIENTE,
    Permiso.REGISTRAR_PAGOS,
    Permiso.ELIMINAR_ASISTENCIA_DEL_DIA,
    Permiso.GESTIONAR_ALERTAS,
    Permiso.VER_CASILLEROS,
    Permiso.ASIGNAR_CASILLERO,
    Permiso.LIBERAR_CASILLERO,
    Permiso.REGISTRAR_INVITADOS,
    Permiso.REPORTES_BASICOS,
    Permiso.AYUDA,
})

# Decisión del dueño (22/12/2026): registrar asistencias e invitados, y consultar
# clientes y casilleros. Ni con la clave de un administrador puede cobrar: para eso entra
# Recepción o el administrador.
_COLABORADOR = frozenset({
    Permiso.REGISTRAR_ASISTENCIA,
    Permiso.VER_CLIENTES,
    Permiso.VER_CASILLEROS,
    Permiso.REGISTRAR_INVITADOS,
    Permiso.AYUDA,
})

PERMISOS_POR_ROL: dict[str, frozenset[Permiso]] = {
    ROL_RECEPCION: _RECEPCION,
    ROL_COLABORADOR: _COLABORADOR,
    ROL_ADMIN: frozenset(Permiso),
}


@dataclass(frozen=True)
class UsuarioActual:
    """Quién tiene la sesión abierta. Lo crea el servicio de sesión al iniciar."""

    id: int
    usuario: str
    nombre_completo: str
    rol: str
    debe_cambiar_clave: bool = False

    @property
    def es_admin(self) -> bool:
        return self.rol == ROL_ADMIN

    @property
    def nombre_rol(self) -> str:
        return ROLES.get(self.rol, self.rol)

    def puede(self, permiso: Permiso) -> bool:
        return tiene_permiso(self.rol, permiso)


def tiene_permiso(rol: str, permiso: Permiso) -> bool:
    return permiso in PERMISOS_POR_ROL.get(rol, frozenset())


def exigir(actual: UsuarioActual | None, permiso: Permiso) -> None:
    """Lanza ErrorPermiso si no hay sesión o el rol no tiene el permiso."""
    if actual is None:
        raise ErrorPermiso("Debe iniciar sesión para realizar esta acción.")
    if not tiene_permiso(actual.rol, permiso):
        raise ErrorPermiso("No tiene permiso para realizar esta acción.")


def puede_reactivar(actual: UsuarioActual) -> bool:
    """Reactivar un cliente inactivo es libre (decisión del dueño, 02/12/2026): lo puede
    hacer el administrador y también Recepción, sin clave. Inactivar sigue siendo solo
    del administrador."""
    return actual.puede(Permiso.ACTIVAR_CLIENTES) or actual.puede(Permiso.REGISTRAR_PAGOS)
