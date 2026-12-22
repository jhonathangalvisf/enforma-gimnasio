# Usuarios

Los usuarios son las personas que entran al sistema: el administrador, el personal de recepción y los colaboradores (por ejemplo, entrenadores). Se manejan en **Configuración → Usuarios** y es **solo para el administrador**.

Lo recomendado es **un usuario por persona**, para que en los recibos, la caja y la auditoría quede quién hizo cada cosa. No comparta usuarios ni contraseñas.

## Roles

| Rol | Qué puede hacer |
|---|---|
| **Recepción** | Registrar ingresos, casilleros (sin cobro), invitados y alertas. Reactivar clientes inactivos (sin clave). **Con la clave de un administrador, cada vez:** inscribir clientes, renovar membresías y registrar pagos (siempre completos; renovar pide la clave también al administrador), y abrir el módulo Pagos (su caja de hoy). Modificar solo los datos de contacto de los clientes. Ver los reportes del día. Eliminar asistencias y visitas solo de hoy. |
| **Colaborador** | Solo registrar asistencias e invitados, y consultar clientes (uno a la vez) y casilleros. No ve pagos ni valores, y no puede cobrar, renovar, inscribir, modificar datos ni asignar o liberar casilleros, **ni siquiera con la clave de un administrador**. Es el rol recomendado para entrenadores. |
| **Administrador** | Todo lo anterior y además: anular pagos y membresías, aplicar descuentos, activar e inactivar clientes, modificar todos los datos, ver todos los reportes y la caja de cualquier día, crear casilleros, y entrar a Configuración (parámetros, planes, usuarios y auditoría). |

## Crear un usuario

1. Pulse **Nuevo usuario**.
2. Escriba el **nombre completo**, el **usuario** (con el que entrará, por ejemplo "maria") y elija el **rol**.
3. Escriba una **contraseña inicial** dos veces (mínimo 8 caracteres).
4. Pulse **Guardar**.

La primera vez que la persona entre, el sistema le pedirá cambiar esa contraseña por una que solo ella conozca.

## Editar

Seleccione el usuario y pulse **Editar** para cambiar el nombre, el usuario o el rol.

## Restablecer la contraseña

Si alguien olvidó su contraseña, selecciónelo y pulse **Restablecer contraseña**. Escriba una contraseña temporal dos veces y désela a la persona: deberá cambiarla al entrar. El administrador nunca ve las contraseñas de los demás.

## Desactivar o activar

Cuando alguien deja de trabajar en el gimnasio, selecciónelo y pulse **Desactivar**. Ya no podrá entrar, pero su nombre sigue en el historial (recibos, caja, auditoría). Los usuarios **no se borran**. Con **Activar** vuelve a tener acceso.

Para que nunca quede el sistema sin administrador:

- Nadie puede desactivarse a sí mismo ni quitarse el rol de administrador.
- No se puede desactivar ni cambiarle el rol al **último administrador activo**.

Si se desactiva a alguien o se le cambia el rol mientras tiene la sesión abierta, el cambio aplica de inmediato.

## Bloqueo por contraseñas equivocadas

Si alguien escribe mal la contraseña varias veces seguidas, su usuario queda bloqueado unos minutos. Los intentos y el tiempo se ajustan en [Configuración](tema:configuracion) → Parámetros → Seguridad. Todos los intentos fallidos quedan en la auditoría.
