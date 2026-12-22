# Casilleros

Aquí se manejan los casilleros: a quién se le asigna cada uno, hasta cuándo está pagado, cuándo se renueva y cuándo se libera.

## Reglas importantes

- **Un cliente tiene como máximo un casillero**, y **un casillero tiene como máximo un cliente**. El sistema no deja asignar un segundo.
- El casillero tiene **su propio vencimiento**, distinto al de la membresía. Por defecto cada pago cubre 30 días, que se cuentan como un mes del calendario (pagado el 03/12, vence el 02/01).
- **Zonas:** los casilleros de la zona **hombres** son solo para hombres, los de **mujeres** solo para mujeres, y los **mixtos** para cualquiera. Al asignar, el sistema solo ofrece los casilleros de la zona que le corresponde al cliente.
- **Distribución del gimnasio (1 al 411):** mujeres del 1 al 49 y del 276 al 294; hombres del 50 al 110, del 251 al 275 y del 307 al 328; el resto son mixtos. Así quedan al instalar y al importar el programa anterior. El administrador puede cambiar la zona de un casillero con **Editar…**.
- Si alguien ya tenía un casillero de la otra zona, lo conserva: en la lista su zona sale **en rojo**. Con la situación **Ocupado fuera de su zona** se ven todos; use **Cambiar de casillero…** para pasarlo a uno de su zona.
- Un casillero **nunca se libera solo**: el sistema sugiere cuáles liberar y una persona lo confirma.

## Si usted es Colaborador

Puede **consultar** qué casilleros están libres u ocupados, por quién y hasta cuándo están pagados, y ver su **Historial**. Con doble clic en uno ocupado se abre la ficha del cliente. Asignar, renovar, cambiar y liberar lo hace Recepción o el administrador.

## La pantalla Casilleros

Arriba se ven los totales: **disponibles, ocupados, en mantenimiento, vencidos y sugeridos para liberar**. Debajo, la lista con filtros por estado, zona, sexo de quien lo ocupa y situación (casillero vencido, casillero por vencer, membresía del cliente vencida, sugerido liberar u ocupado fuera de su zona). Puede buscar por número de casillero, código o nombre del cliente.

Haga **doble clic** sobre un casillero para asignarlo (si está libre) o renovarlo (si está ocupado).

## Asignar un casillero por código del cliente

Es la forma más rápida. No hace falta buscar el casillero en la lista ni que el cliente pague la mensualidad:

1. Pulse el botón grande **Asignar casillero por código del cliente…**.
2. Escriba el **código del cliente** (o pase el carnet por el lector) y presione **Enter**. Aparece su nombre y los casilleros libres de su zona.
3. Escriba el **número del casillero** que eligió (por ejemplo 15; no hace falta escribir 015). El sistema avisa en rojo si el casillero es de la otra zona, está ocupado, en mantenimiento o no existe; en verde si está libre.
4. Revise los **días** y el **monto** (el sugerido es el precio del casillero de Configuración).
5. Pulse **Asignar y cobrar**. Se registra el pago y el **recibo** sale en la impresora, como cualquier otro pago. Recepción necesita la clave de un administrador para cobrar.

Si antes seleccionó un casillero libre en la lista, el número ya viene escrito.

## Cambiar de casillero por código del cliente

Para el cliente que ya tiene casillero y, con el tiempo, quiere otro que esté libre:

1. Pulse el botón grande **Cambiar casillero por código…**.
2. Escriba el **código del cliente** (o pase el carnet por el lector) y presione **Enter**. Aparece el casillero que tiene ahora, hasta cuándo está pagado y los libres de su zona.
3. Escriba el **número del casillero nuevo**. El sistema avisa en rojo si es el mismo que ya tiene, es de la otra zona, está ocupado, en mantenimiento o no existe; en verde si está libre.
4. Pulse **Cambiar de casillero**.

**No se cobra nada:** el casillero nuevo conserva la misma fecha de vencimiento y lo que el cliente ya pagó. El casillero anterior queda **libre** de inmediato y el cambio queda en el historial de los dos casilleros y en la auditoría.

Si antes seleccionó en la lista el casillero del cliente, su código ya viene escrito; si seleccionó uno libre, ese número viene como casillero nuevo.

## Asignar un casillero desde la lista

1. Seleccione un casillero disponible y pulse **Asignar…**.
2. Escriba el código, documento, nombre o teléfono del cliente y presione **Enter**.
3. Revise la fecha de inicio y los **días** que cubre el pago.
4. Si el cliente paga en ese momento, ponga el **monto** y el **método** de pago (con referencia si es tarjeta o transferencia).
5. Pulse **Asignar casillero**. Si registró pago, el recibo sale en la impresora.

También se puede asignar desde la **ficha del cliente**, en la pestaña **Casillero** → **Asignar casillero…**. Ahí solo aparecen los casilleros libres de su zona.

El pago del casillero se registra **al asignarlo o renovarlo**, para que la fecha de vencimiento se mueva con el pago. También se puede cobrar **junto con la mensualidad** (al inscribir o al renovar la membresía), en el mismo recibo, o solo el casillero desde la pantalla **Pagos** → **Pagar casillero…**. El casillero siempre se elige a mano entre los libres.

## Renovar

Seleccione el casillero y pulse **Renovar…** (o en la ficha, **Renovar casillero…**). Si el casillero todavía está al día, el nuevo periodo empieza el día siguiente al vencimiento; si ya venció, empieza hoy.

## Cambiar de casillero

**Cambiar de casillero…** pasa al cliente a otro casillero libre **conservando lo que ya pagó**. El anterior queda en el historial con la nota "Cambio al casillero X".

## Liberar

Seleccione el casillero y pulse **Liberar…**. Elija el motivo: **vencido**, **ya no lo quiere**, **cliente inactivo** u **otro** (con detalle). El casillero vuelve a quedar disponible y en el historial queda la fecha, quién lo liberó y el motivo.

Cuando se inactiva a un cliente que tiene casillero, el sistema pregunta si se libera o se conserva.

## Sugeridos para liberar

El sistema marca "sugerido liberar" cuando el cliente está **inactivo** o cuando el casillero lleva **vencido más de 15 días** (el administrador cambia este número en Configuración). Aparece en la lista, en la ficha del cliente y en la tarjeta de Recepción. Revise el caso y libérelo si corresponde.

## En Recepción

La tarjeta del cliente muestra "Casillero 015 pagado hasta…", "vence en N días" o "vencido hace N días". Si la membresía está bien pero el casillero venció, la tarjeta sale **amarilla** ("BIENVENIDO · CASILLERO VENCIDO") y el cliente puede entrar: es el momento de ofrecerle renovar.

## Historial y ficha

- **Historial:** todos los clientes que han tenido ese casillero, con fechas, "pagado hasta" y quién lo liberó.
- **Ficha del cliente:** abre la ficha de quien lo ocupa.

## Pestaña "Asignados y liberados por día"

Elija una fecha y pulse **Consultar** para ver qué casilleros se asignaron y cuáles se liberaron ese día.

## Exportar

Las listas se pueden **Exportar a Excel**, **Exportar a PDF** o **Imprimir**.

## Solo el administrador

- **Nuevo casillero…:** crea uno con número, zona y notas.
- **Crear varios…:** crea un rango de una vez (por ejemplo del 1 al 50, con prefijo "A-"). Omite los que ya existen.
- **Editar…:** cambia número, zona o notas. No deja poner en una zona que no corresponda a quien lo ocupa.
- **Mantenimiento:** saca un casillero de uso con una nota (por ejemplo "chapa dañada"). Si está ocupado, primero hay que liberarlo. Cuando está en mantenimiento, el mismo botón dice **Habilitar** y lo vuelve a poner disponible.
- **Corregir vencimiento…:** cambia la fecha "pagado hasta" con un motivo, por ejemplo después de anular un pago de casillero.

Los casilleros no se borran; si ya no se usan, se ponen en mantenimiento.
