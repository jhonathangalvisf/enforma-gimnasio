# Pagos, membresías y caja

Este tema explica cómo se venden y renuevan las membresías, cómo se registran los pagos (no hay abonos), cómo se imprimen los recibos y cómo se hace el cierre de caja.

**Las membresías y los pagos se registran desde la ficha del cliente.** Búsquela con **Ctrl+K**. El módulo **Pagos** del menú muestra la caja del día.

## Clave de administrador (Recepción)

Recepción solo puede cobrar con la **clave de un administrador**, y se pide **cada vez**:

- Al **registrar cualquier pago**: mensualidad, saldo antiguo, casillero u otro (desde la ficha, con **F2** en Recepción o desde Pagos).
- Al **inscribir un cliente nuevo**. La misma clave sirve para cobrar la mensualidad de esa inscripción (y el casillero, si lo pidió): no se pide dos veces.
- Al **abrir el módulo Pagos**. Mientras la pantalla esté abierta se puede ver la caja y consultar; al salir del módulo se vuelve a bloquear.

**Ver los pagos pide la clave a todos, también al administrador**, para que no queden a la vista de cualquiera que pase frente al computador:

- Al entrar al **módulo Pagos** (se vuelve a bloquear al salir).
- En la **ficha del cliente**, la pestaña **Pagos** aparece con un candado: pulse **Ver pagos con clave de administrador…** (vale mientras esa ficha esté abierta).

Aparece una ventana donde el administrador escribe su **usuario y contraseña**. Si se equivoca, cuenta para el bloqueo igual que al iniciar sesión. Si el cobro falla por otro motivo (por ejemplo falta la referencia), al corregirlo no se vuelve a pedir la clave. Cada cobro queda en la auditoría con el administrador que lo autorizó.

Si quien trabaja es administrador, no se le pide nada.

## Membresía y plan

- Un **plan** es lo que se vende: por ejemplo Mensual (30 días), Quincenal (15), Trimestral (90) o Día (1). El administrador los crea y les pone precio en [Configuración](tema:configuracion) → Planes.
- Una **membresía** es un plan vendido a un cliente, con fecha de inicio y de vencimiento.
- El vencimiento se calcula solo. Los planes de **30 días** (y sus múltiplos: 60, 90, 180, 360) y el de **365** duran **meses completos del calendario**: vencen el día anterior al mismo día del mes siguiente. Por ejemplo, si paga el 03/12/2026 vence el 02/01/2027, sin importar si el mes tiene 30 o 31 días. Si ese día no existe (paga el 31/01), vence el último día del mes (28/02, o 29/02 en año bisiesto).
- Los demás planes (Semana, Quincena, Día…) se cuentan por días: **inicio + días del plan − 1**. El cliente puede entrar hasta el día de vencimiento inclusive.

## Vender o renovar una membresía

1. Abra la ficha del cliente y vaya a la pestaña **Membresías** y pulse **Renovar membresía (Ctrl+R)**. También puede hacerlo desde la lista de [Clientes](tema:clientes): seleccione al cliente y pulse **Renovar membresía** (o clic derecho → Renovar membresía). Desde Recepción, con el cliente en la tarjeta, presione **Renovar ahora (F2)**.
2. **Se pide la clave de un administrador antes de abrir la ventana**, también si el programa está abierto con un usuario administrador (dentro del módulo Clientes, ya abierto con la clave, no se vuelve a pedir). Si la clave no es correcta o pulsa Cancelar, no se abre nada. Esa misma clave sirve para el cobro: no se vuelve a pedir al registrar.
3. Siempre viene elegido el plan **Mensual**, para todos los clientes (al día, vencidos o inactivos), aunque antes hayan pagado otro plan. Cambie el plan a mano solo si el cliente quiere otro.
4. Revise la fecha en que **inicia**. Debajo aparece hasta cuándo **vence**: se calcula sola desde la fecha de inicio, pero si hace falta puede cambiarla a mano. Si la cambia, aparece «Cambiada a mano» con la fecha que daba el plan y el botón **Volver a la calculada**. Si después cambia la fecha de inicio o el plan, el vencimiento se vuelve a calcular.
5. En **Pago completo** el **monto** ya trae el valor total del plan y no se puede cambiar (no se reciben abonos). Elija el **método** (efectivo, tarjeta o transferencia) y la **referencia** (obligatoria con tarjeta o transferencia: el número de aprobación o de la transacción).
6. Si el cliente también paga el **casillero**, marque **Pagar también el casillero (en el mismo recibo)**: si ya tiene uno, se renueva; si no, elija a mano uno libre de su zona. Ponga los días y el valor.
   - Si el cliente **no va a venir** este mes pero quiere dejar su casillero reservado, marque **Pagar SOLO el casillero**: el plan y las fechas de la mensualidad se apagan, se cobra solo el valor del casillero, sale su recibo y la vigencia de la membresía no cambia.
7. Pulse **Registrar**. Si dejó marcada la casilla **Imprimir el recibo al guardar**, el recibo sale **directo en la impresora predeterminada** de Windows (no hay que abrir el PDF).

### Mensualidad y casillero en un solo recibo

Cuando se pagan juntos, sale **un solo recibo con un solo número** (por ejemplo R-000123) que trae los dos conceptos, cada uno con su valor, y el **total pagado**. Los dos usan el mismo método de pago.

### Cuándo empieza la nueva membresía

- Si el cliente **todavía está vigente**, la nueva membresía empieza **el día siguiente** a su vencimiento actual, para que no pierda días. (El administrador puede cambiar esta regla para que empiece hoy.)
- Si **ya está vencido**, empieza **hoy** o en la fecha que se elija.
- Recepción puede poner una fecha de inicio de hasta 30 días atrás; más atrás solo el administrador. Nunca más de 90 días adelante.
- El vencimiento cambiado a mano no puede ser antes de la fecha de inicio ni más de un año después del que da el plan. Queda anotado en la auditoría junto con el vencimiento que daba el plan.
- No se pueden vender membresías a clientes inactivos ni con planes desactivados.

### Solo pagos completos (no hay abonos)

En el gimnasio solo se registran membresías **pagadas completas y por adelantado**. No se puede registrar una membresía sin pago ni cobrar una parte (abono): el sistema lo rechaza aunque se intente.

Si un cliente quedó con **saldo pendiente de antes** (de cuando se recibían abonos), en Recepción la tarjeta sale amarilla con "SALDO PENDIENTE" y la ficha muestra el aviso arriba. Para cobrarlo, en la pestaña **Membresías** de la ficha pulse **Pagar saldo pendiente…**: se cobra el saldo completo de una vez. Ese botón solo aparece si hay saldo.

### Precio distinto o descuento (solo administrador)

Solo el administrador puede cambiar el **precio** del plan en una venta. Cuando el precio es distinto, el sistema pide el **motivo** del descuento y queda en la auditoría.

## Otros pagos

En la pestaña **Pagos** de la ficha, **Pagar mensualidad…** abre la renovación de la membresía (la vigencia se actualiza y sale en el recibo). **Otro concepto (no es mensualidad)…** sirve solo para cobros que no son membresía ni casillero (concepto "Otro"): **no cambia la vigencia**, y su recibo dice hasta qué día está al día el cliente.

### Pagar solo el casillero

Desde la ventana de la mensualidad (Recepción **F2**, la lista de Clientes o la ficha): marque **Pagar SOLO el casillero**.


En la pantalla **Pagos**, pulse **Pagar casillero…** y escriba el código, documento o nombre del cliente. Si no tiene casillero, elija **a mano** uno libre de su zona; si ya tiene uno, se renueva. Ponga los días y el valor y pulse el botón de guardar. Sale un recibo propio con el **siguiente número consecutivo**. También se puede hacer desde [Casilleros](tema:casilleros) o desde la pestaña Casillero de la ficha.

## Recibos

Cada recibo tiene un **número consecutivo** (por ejemplo R-000123) que nunca se repite. Un recibo puede tener dos conceptos cuando la mensualidad y el casillero se pagan juntos; si después se anula uno de los dos, el recibo lo muestra como ANULADO y el total solo cuenta el otro. El recibo mide **21,5 × 9,5 cm**: un tercio de hoja carta, así de cada hoja salen 3 recibos. Trae el logo y los datos del gimnasio (NIT, dirección, teléfono), el cliente, el concepto, las fechas, el método, el valor, el saldo que quedó y quién atendió.

Al registrar cualquier pago (renovación, inscripción, mensualidad con casillero o solo casillero) el recibo se **imprime solo** en la **impresora predeterminada** de Windows. Para que salga en otra impresora, márquela como predeterminada en Windows (Configuración → Impresoras y escáneres). Si no hay impresora de papel (o la predeterminada es una que guarda archivos, como «Microsoft Print to PDF»), el programa solo avisa: el pago queda guardado y el recibo se puede sacar después. Si la impresora no responde, avisa y abre el PDF para imprimirlo a mano.

Para verlo o reimprimirlo, seleccione el pago y pulse **Ver / imprimir recibo** (en la ficha o en la pantalla Pagos). Se abre en el visor de PDF del computador, desde donde se imprime. Los recibos **no se guardan** en el computador: el pago queda en el historial y el recibo se vuelve a sacar cuando se necesite.

El recibo no es una factura electrónica.

## Anular un pago o una membresía (solo administrador)

Los pagos y las membresías **no se borran**: se anulan con un **motivo** obligatorio.

- **Anular pago…:** en la ficha (pestaña Pagos) o en la pantalla Pagos. El pago deja de sumar en la caja y en los reportes, y su recibo se reimprime con la marca "ANULADO".
- **Anular membresía…:** en la pestaña Membresías. Anula también todos sus pagos con el mismo motivo.

**Si se anula el pago de una renovación** (por ejemplo, se cobró al cliente equivocado), la mensualidad de ese pago también se anula y la **vigencia vuelve a la fecha que tenía antes**. No queda ningún saldo pendiente. Un aviso muestra la fecha con la que queda el cliente.

Si se anula el pago de una **renovación de casillero**, el casillero vuelve a la fecha de vencimiento que tenía antes. Si era el pago de un casillero recién asignado, la fecha no cambia: el administrador la ajusta con **Corregir vencimiento** o libera el casillero en Casilleros.

## Cierre de caja (pantalla Pagos)

Muestra los pagos de un día con totales por **método** (efectivo, tarjeta, transferencia), el **total del día**, los **anulados** (se ven pero no suman), la tabla **por usuario** y la lista de **pagos del día**.

- **Recepción** ve solo **su propia caja de hoy**, después de que un administrador escriba su clave.
- **El administrador** elige cualquier **día** y cualquier **usuario** (o todos), y pulsa **Actualizar**.

Al final del turno, compare el efectivo que hay en la caja con el total de "Efectivo" de su cierre. El administrador también tiene el cierre en [Reportes](tema:reportes), con exportación a Excel y PDF.

## Preguntas frecuentes

**Me equivoqué en el monto de un pago.**
Pida al administrador que lo anule con el motivo y registre el pago otra vez.

**El cliente quiere pagar por adelantado.**
Renueve normalmente: si todavía está vigente, la nueva membresía empieza cuando termine la actual.

**No aparece ningún plan al renovar.**
No hay planes activos. El administrador debe activarlos en Configuración → Planes.

## Consultar pagos

En el módulo **Pagos**, pestaña **Consultar pagos**:

- **Por cliente:** escriba el código, el nombre o el documento y presione **Enter** o **Buscar cliente**. Salen todos sus pagos.
- **Por fecha de pago:** quite **Todas las fechas**, elija **desde** y **hasta** y pulse **Consultar**. También puede filtrar por método y concepto.
- Arriba de la tabla sale la cantidad y el total. Los pagos anulados se ven en rojo y **no suman**.
- **Exportar a Excel** o **Exportar a PDF** guarda la consulta. **Ver / imprimir recibo** (o doble clic) abre el recibo del pago elegido.

Recepción solo puede consultar los pagos de un cliente. Las consultas generales son para el administrador.

## Borrar pagos (solo administrador, con clave de seguridad)

Está en la pestaña **Borrar pagos** y pide una **clave de seguridad** distinta de la contraseña de inicio de sesión. Tiene dos formas: **Hasta una fecha** (los pagos antiguos de todos) y **De un cliente** (solo los pagos que usted marque de un cliente).

- **La primera vez** cree la clave: escriba su contraseña de administrador y la nueva clave dos veces. Guárdela bien: para cambiarla hace falta la clave actual.
- Después de 5 intentos fallidos el apartado se bloquea 15 minutos. Al salir de la pestaña se vuelve a pedir la clave.

### Hasta una fecha

Sirve para dejar en el sistema solo los pagos recientes.

1. Elija **Borrar pagos hasta el** (la fecha incluida; tiene que ser anterior a hoy).
2. Pulse **Ver qué se borraría**: dice cuántos pagos, por cuánto dinero y de qué fechas.
3. Escriba el **motivo** y pulse **Borrar pagos…**. Confirme.

Antes de borrar, el programa hace **siempre** una copia de seguridad cifrada y un **Excel** con todos los pagos que se quitan (carpeta `depuraciones` dentro de los datos del programa). Si la copia no se puede hacer, no se borra nada.

Se borran **todos** los pagos hasta esa fecha, también los de clientes con la mensualidad vigente. El **vencimiento de los clientes no cambia** y no les aparece saldo pendiente. Los pagos borrados ya no salen en el historial del cliente, el cierre de caja ni los reportes. Los **pagos de hoy** no se borran: use **Anular** en la ficha del cliente. La numeración de los recibos sigue sin repetirse.

### De un cliente

1. Escriba el **código del cliente** y pulse **Buscar pagos** (o Enter). Salen todos sus pagos.
2. Marque la casilla de los pagos que quiere borrar, o pulse **Marcar todos**.
3. Escriba el **motivo** y pulse **Borrar pagos marcados…**. El aviso dice cuántos pagos se borran y cómo queda el vencimiento. Confirme.

- Si borra el pago de una **mensualidad**, se borra esa mensualidad (con todos sus pagos) y el **vencimiento del cliente vuelve al de la mensualidad anterior**. Si no le queda ninguna, queda sin membresía.
- Los **pagos de hoy no se pueden borrar**: aparecen sin casilla. Para esos use **Anular** en la ficha del cliente.
- El vencimiento de un casillero no cambia al borrar su pago.
- Igual que arriba, antes de borrar se hacen la copia de seguridad y el Excel, y queda en la auditoría.

Si se borró algo por error, la única forma de recuperarlo es [restaurar la copia de seguridad](tema:backups) hecha justo antes.
