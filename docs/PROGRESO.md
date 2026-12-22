# Progreso

## Rol Colaborador ✅ (22/12/2026, versiones 1.1.18 y 1.1.19)

### Qué pidió el dueño
- Un usuario para entrenadores y colaboradores que solo pueda registrar asistencias y consultar clientes, sin poder cobrar ni renovar.

### Qué se hizo
- Rol `colaborador` en `servicios/permisos.py` con cinco permisos: registrar asistencia, ver clientes, ver casilleros, registrar invitados y ayuda. Los servicios rechazan lo demás, aunque un administrador escriba su clave.
- `obtener_ficha` no le entrega pagos, precios ni saldos (se quitan en el servicio, no solo en la pantalla).
- Pantallas: ve Recepción, Clientes, Asistencia, Casilleros, Invitados y Ayuda. Clientes es «Consultar cliente» (`PantallaConsultaClientes`): busca uno a la vez y abre la ficha de solo lectura, sin registrar ingresos. No aparecen los botones de renovar, modificar, casillero, alertas ni eliminar asistencias.
- (1.1.19, pedido del dueño) Casilleros solo de consulta: permiso nuevo `VER_CASILLEROS`, sin botones de asignar, renovar, cambiar ni liberar, y sin la columna de teléfonos. Invitados: registra invitados y visitas; no corrige datos ni elimina visitas.
- Al crear o editar un usuario, debajo del rol se explica qué puede hacer.
- Migración 0014: el CHECK de `usuarios.rol` acepta el rol nuevo.
- Pruebas en `test_colaborador.py`.

### Decisiones
- La consulta del colaborador y su Ctrl+K no piden clave, porque el dueño pidió que pudiera consultar. La lista completa y los contadores siguen protegidos.
- «Ingreso autorizado» (F3) sigue disponible porque exige la clave de un administrador.
- La tarjeta de Recepción sigue avisando el saldo antiguo de un cliente, si lo tiene.
- La migración corrige la definición en `sqlite_master`: volver a crear `usuarios` falla en una base en uso (foreign_keys=ON).

### Pendientes
- Prueba del dueño con el instalador 1.1.19 (incluye la 1.1.17).

## Borrar pagos antiguos conservando la vigencia ✅ (22/12/2026, versión 1.1.17)

### Qué reportó el dueño
- En Pagos → Borrar pagos → Hasta una fecha no salían los pagos de prueba del 18 y 21 de diciembre; con la fecha de este año avisaba que borraría pagos, pero seguían en el historial del cliente.

### Causas
- La fecha propuesta era la de hace un año (22/12/2025).
- Se conservaban la última membresía de cada cliente **y sus pagos**, así que los pagos recientes nunca se borraban.

### Qué se hizo
- Ahora se borran **todos** los pagos hasta la fecha elegida. Se conservan la última membresía de cada cliente y las que terminan después del corte: el vencimiento no cambia.
- Columna nueva `membresias.pagado_borrado` (migración 0013): valor de los pagos válidos que se borraron. Cuenta como pagado en la ficha, el recibo y el reporte de morosos, para no mostrar un saldo pendiente falso.
- La fecha propuesta es ayer y se pone al día cada vez que se entra al apartado. Los textos y la confirmación dicen que el vencimiento no cambia y que esos pagos salen del historial, la caja y los reportes.
- Ayuda de Pagos y RN-07 actualizadas. Pruebas nuevas en `test_consulta_depuracion_pagos.py` y `test_ui_pagos_consulta.py`.

### Decisiones
- Elegida por el dueño (22/12/2026): borrar los pagos y conservar la vigencia. Reemplaza la regla de no borrar los pagos de la última membresía.
- Los pagos de hoy siguen sin borrarse aquí: se anulan. «De un cliente» no cambia: ahí se borra también la mensualidad.
- La migración usa ALTER TABLE directo: el modo por lotes de Alembic falla si ya hay pagos (foreign_keys=ON).

### Pendientes
- Prueba del dueño con el instalador 1.1.17.

## Anular el pago de una renovación devuelve la vigencia anterior ✅ (18/12/2026, versiones 1.1.15 y 1.1.16)

### Qué reportó el dueño
- Al anular el pago de una renovación mal hecha, el cliente quedaba con la vigencia nueva (como si hubiera pagado) y con un aviso de "saldo pendiente" por el valor del plan.

### Qué se hizo
- `ServicioPagos.anular_pago` ahora devuelve `PagoAnulado`. Si el pago es de una mensualidad y esta se queda sin pagos válidos, la mensualidad también se anula (motivo «Pago R-xxxxxx anulado: …», auditoría `membresia_anulada` con `por_pago_anulado` y `vigencia_vuelve_a`). Como la vigencia se calcula con la última membresía activa, vuelve sola a la anterior y desaparece el saldo falso.
- Si el pago es de una renovación de casillero y el casillero sigue con el vencimiento de esa renovación, vuelve al vencimiento anterior (sacado de la auditoría `casillero_renovado` del mismo recibo) y queda auditado como `casillero_vencimiento_corregido`.
- La ficha y la pantalla Pagos avisan al anular con qué fecha quedó el cliente (`comunes.informar`, aviso que no bloquea).
- Ayuda de Pagos actualizada. Pruebas nuevas en `test_pagos.py`, `test_mensualidad_casillero.py` y `test_ui_pagos.py`.

- **Recibo sin guardar archivos (mismo PR):** al registrar un pago el recibo va directo a la impresora sin crear un PDF. Si la predeterminada de Windows es una impresora que guarda archivos («Microsoft Print to PDF», XPS, OneNote, Fax) ya no se usa, porque abría «Guardar resultado de impresión» y fallaba por permisos: solo se avisa que no se imprimió y que el pago quedó guardado. «Ver recibo» crea el PDF en la carpeta temporal de Windows, no en la carpeta de datos.
- **Fecha de hoy con el programa abierto varios días (mismo PR):** las pantallas se crean una vez al iniciar sesión, así que sus campos de fecha se quedaban en el día en que se abrió el programa (p. ej. el cierre de caja de Recepción seguía en el día anterior). La ventana principal revisa cada minuto y al cambiar de módulo si cambió el día; si cambió, los campos de fecha que mostraban «hoy» pasan al nuevo día (los que el usuario cambió a otra fecha se quedan) y se refresca la lista de Recepción (`comunes.actualizar_fechas_de_hoy`).
- **Renovar dentro de Clientes sin volver a pedir la clave (mismo PR, pedido del 18/12):** si el módulo de Clientes ya se abrió con la clave, «Renovar membresía» (lista o ficha abierta desde ahí) no la pide otra vez. `ServicioAutorizaciones.derivar` saca una autorización de pago de un solo uso de la del módulo (solo esa combinación, `DERIVABLES`). En Recepción, Asistencia y la ficha abierta desde Recepción se sigue pidiendo cada vez. Al salir del módulo la autorización se olvida.
- **Códigos ausentes primero (mismo PR, pedido del 18/12):** al inscribir se sugiere el menor código que nadie tiene entre 1 y el parámetro «codigos_ausentes_hasta» (por defecto 9833, el dueño lo pidió así; 0 = apagado). Dar un código ausente no mueve el consecutivo; cuando no falta ninguno sigue el consecutivo de siempre. Sin migración (es un parámetro de `config`).
- **Fecha al volver a abrir Enforma:** abrirlo otra vez estando abierto solo trae al frente la ventana existente (instancia única), por eso seguía mostrando el día anterior. La revisión del cambio de día también se hace al activar la ventana.
- (1.1.16) Borrar pagos → De un cliente: la lista de pagos tiene altura mínima de 6 filas (en el PC del dueño quedaba de una fila).
- Revisado: Borrar pagos → Hasta una fecha nunca borra la última membresía de cada cliente, así la vigencia no cambia; se reforzó la prueba.

### Decisiones
- Si la membresía tiene otro pago válido (saldos de cuando se recibían abonos), solo se anula ese pago y la membresía sigue.
- El pago de un casillero recién asignado no cambia la fecha del casillero (no hay una anterior); se corrige o libera a mano.
- Sin migración.

### Pendientes
- Ninguno.

## Vencimiento editable al renovar ✅ (17/12/2026, versión 1.1.14)

### Qué pidió el dueño
- Al renovar (o registrar) una membresía, poder cambiar a mano también la fecha de **vencimiento**, que por defecto sigue saliendo de la fecha de inicio y el plan.

### Qué se hizo
- `ServicioPagos.registrar_membresia`, `membresia_en_sesion` y `ServicioCasilleros.mensualidad_con_casillero` reciben `fecha_fin` opcional. Sin ella se calcula como antes. Con ella: no puede ser antes del inicio ni más de 366 días después del vencimiento calculado (`DIAS_FIN_EXTRA_MAXIMO`). Si difiere del calculado, la auditoría `membresia_registrada` guarda `fin_cambiado_a_mano` y `fin_calculado`.
- `DialogoMembresia`: «Vence» es ahora un campo de fecha (`campo_fin`) con la fecha calculada. Al cambiar inicio o plan se recalcula; si se cambia a mano aparece la nota «Cambiada a mano (según el plan vencería el …)» y el botón **Volver a la calculada**. Con «Pagar SOLO el casillero» se desactiva.
- Ayuda de Pagos actualizada. Pruebas nuevas en `test_pagos.py` y `test_ui_pagos.py`.

### Decisiones
- Sin migración: la columna `fecha_fin` ya existía; solo cambia cómo se elige.
- Cualquiera que pueda renovar puede cambiar el vencimiento, porque renovar ya pide la clave de administrador.

### Pendientes
- Ninguno.

## Actualizar datos desde el programa anterior ✅ (16/12/2026, versiones 1.1.11 a 1.1.13)

### Qué pidió el dueño
- El botón «Importar de verdad» estaba apagado porque ya se había importado una vez (en las pruebas). El dueño quiere traer los datos del programa viejo **cada vez que quiera**, mientras usa los dos programas, sin apartar la base.

### Qué se hizo
- El botón se llama ahora **«Actualizar datos»** (Configuración → Importar datos) y siempre está habilitado. Debajo dice la fecha de la última actualización.
- `ServicioImportacion.importar(..., guardar=True)` ya no se bloquea tras la primera vez. La primera vez trae todo, como antes; las siguientes (`ResultadoImportacion.actualizacion`) **solo suman lo nuevo**:
  - Clientes con código nuevo: completos (teléfono, vigencia, asistencias, casillero).
  - Clientes que ya estaban (mismo código y mismo documento, o alguno «Sin documento»): si en el programa anterior vencen **más tarde**, se agrega una membresía «Programa anterior» ($0) desde el día siguiente a su vencimiento actual. Nunca se acorta.
  - Asistencias: se agregan las de días en que el cliente no tiene ningún registro.
  - Casilleros: si el cliente no tiene y el casillero está libre, se asigna; si ya tiene ese mismo y allá vence más tarde, se extiende su vencimiento. Choques: no se tocan y se anotan.
  - Invitados nuevos y fechas de visita que falten.
- **No** se cambian nombre, teléfono ni estado de los clientes que ya estaban: las diferencias van a la hoja Problemas («Nombre distinto», «Teléfono distinto», «Estado distinto»). Si el código es de otra persona (otro documento), el cliente no se toca.
- Cada actualización hace antes la copia de seguridad obligatoria y queda en la auditoría como `actualizacion_programa_anterior` (la primera sigue siendo `importacion_programa_anterior`).
- Ayuda de Configuración y especificación (tabla de permisos) actualizadas.
- **1.1.12, tras la primera prueba del dueño** (1.030 problemas anotados, de ellos unos 950 eran los mismos avisos de lectura de la importación de noviembre: «No tiene documento», «Sexo desconocido», documentos repetidos): en una actualización ya no se repiten los avisos de lectura de los clientes que ya estaban; el resumen dice cuántos se omitieron. Los choques de casillero ahora dicen el número que ya tiene el cliente o el código de quien ocupa el casillero en el sistema nuevo.
- Pruebas: `test_actualizar_suma_solo_lo_nuevo` y `test_codigo_de_otra_persona_no_se_toca` nuevas; ajustadas las que esperaban el bloqueo de la segunda importación. También se arregló `test_pantalla_configuracion_guarda_y_lista`, que fallaba desde el 04/12 porque el filtro de auditoría (últimos 7 días reales) no alcanzaba la fecha fija de las pruebas. **663 pruebas pasan** (6 omitidas fuera de Windows).

### Decisiones
- **Decisión del dueño:** los pagos del programa anterior **solo extienden el vencimiento**; no entran a la caja ni a los reportes de ingresos (sus valores no son reales).
- No se copian cambios de nombre o teléfono hechos en el programa anterior (el dueño aprobó el plan así).
- **1.1.13, decisión del dueño:** un cliente inactivo en Enforma que en el programa anterior está activo y al día (vencimiento desde hoy) se **activa** al actualizar, con auditoría `cliente_activado` (origen «programa anterior»). Antes seguía inactivo aunque se le extendía la vigencia. También aplica a los que ya se extendieron en una actualización anterior. Al revés (activo aquí, inactivo allá) no se cambia; se anota.
- Para pasar Enforma del PC personal al PC del gimnasio se usa lo que ya existe: copia de seguridad y **Copias de seguridad → Restaurar** con la misma contraseña.
- Sin migración.

## Clientes que no han regresado y borrar pagos de un cliente ✅ (03/12/2026, versión 1.1.10)

### Qué pidió el dueño
- Un listado con nombre, código y teléfono de los clientes que no han regresado (vencieron en unas fechas y no renovaron), para llamarlos o escribirles.
- Además del borrado general por fecha, poder borrar los pagos de **un solo cliente** por su código, eligiendo cuáles, con la misma clave y protecciones.

### Qué se hizo
- **Reporte «Clientes que no han regresado»** (`ServicioReportes._no_regresaron`, Reportes → Clientes, solo administrador): se eligen desde y hasta qué fecha vencieron (por defecto el mes anterior). Muestra código, cliente, teléfono, último plan, fecha de vencimiento, días sin renovar, último día que vino (o «Nunca») y si está activo o inactivo. Se exporta a Excel y PDF como los demás.
- **Borrar pagos de un cliente** (`ServicioDepuracion.pagos_cliente`, `vista_previa_cliente`, `borrar_pagos_cliente`): la pestaña de Pagos se llama ahora **Borrar pagos** y, tras la clave de seguridad, tiene dos sub-pestañas: **Hasta una fecha** (lo de antes) y **De un cliente** (código → tabla con casillas, «Marcar todos», motivo, «Borrar pagos marcados…»). El aviso de confirmación dice cuántos pagos y mensualidades se borran y cómo cambia el vencimiento. Antes de borrar: Excel (`depuraciones/pagos_borrados_cliente_<código>_<fecha>.xlsx`) y copia de seguridad cifrada; si alguno falla no se borra nada. Auditoría `pagos_cliente_borrados` con el cliente como entidad. La numeración de recibos no se reutiliza.
- El código común del borrado (copia de seguridad, borrado en una transacción y auditoría, Excel) se separó en `_copia_seguridad`, `_borrar` y `_exportar` para que lo usen los dos modos.
- Ayuda actualizada: `pagos.md` (Borrar pagos, De un cliente) y `reportes.md`.
- Pruebas nuevas: una en `tests/test_reportes.py`, seis en `tests/test_consulta_depuracion_pagos.py` y una en `tests/test_ui_pagos_consulta.py`.

### Decisiones
- **Decisión del dueño:** si se borra el pago de una mensualidad, se borra también esa mensualidad (con todos sus pagos, aunque no estén marcados) y el vencimiento vuelve al de la mensualidad anterior, o el cliente queda sin membresía. Así no quedan mensualidades sin pago que parecerían deudas.
- Los pagos de hoy no se borran (no tienen casilla): se anulan. Si una mensualidad tiene un pago de hoy, no se puede borrar hasta anularlo.
- Al borrar el pago de un casillero, el vencimiento del casillero no cambia.
- El reporte incluye activos e inactivos (columna Estado). Solo cuenta a quien venció hasta ayer; quien vence hoy todavía puede renovar. El «último día que vino» solo cuenta ingresos efectivos no eliminados.
- Opción «correo y cédula o NIT»: la ficha ya tiene documento y correos; el dueño decidió no agregar NIT por ahora.
- Sin migración.

## Fase 12 — Cierre del proyecto ✅ (03/12/2026, versión 1.1.9)

### Qué decidió el dueño
- La Fase 12 del plan era la huella dactilar (opcional). El dueño eligió **«Solo cierre, huella después»**: el gimnasio **no tiene lector de huella** y no se usará por ahora. No se hizo nada de huella; la tabla `biometria` sigue reservada y `clientes.autoriza_biometria_en` sin uso.
- Las copias al USB o disco externo ya existían desde la Fase 9 (Copias de seguridad → Elegir disco externo y «Copiar a otro disco»), así que no se repitieron.

### Qué se hizo
- **Guía impresa de Recepción** (`reportes/guia_recepcion.py`): PDF tamaño carta con letra grande (15 pt, títulos de 19 y 26 pt) pensado para personas mayores: cómo registrar un ingreso, los tres colores en recuadros de color, qué hacer cuando sale rojo (F2, F5, F3), otros casos (F6, ya entró hoy, invitados, tamaño de letra), tabla de teclas y un aviso final («no apague el computador, llame al administrador»). Usa los parámetros actuales (`dias_por_vencer` y `asistencia_duplicada`) y el logo. Se crea con `ServicioReportes.guia_recepcion` (permiso `ayuda`, también Recepción) en `<datos>/reportes/guia_recepcion.pdf`, desde el botón **«Imprimir guía de Recepción»** de la pantalla Ayuda, y se abre en el visor de PDF.
- **Comparar con el programa anterior** (`servicios/comparacion_importacion.py`, `ServicioImportacion.comparar`): botón en Configuración → Importar datos. Copia de nuevo los .DBF a `<datos>/importaciones/<fecha>/origen/` (no toca la carpeta original), los lee y compara por código con la base **sin guardar nada** (solo la auditoría `comparacion_programa_anterior`). Revisa: que el cliente exista, nombre (sin tildes ni mayúsculas), documento, activo/inactivo, vencimiento de la mensualidad (última membresía no anulada) y casillero ocupado. Resume clientes al día, casilleros ocupados y asistencias de los dos programas. Informe Excel con hojas **Resumen**, **Diferencias** y **Avisos**. Se puede repetir durante las semanas en paralelo.
- Ayuda actualizada: `configuracion.md` (Comparar con el programa anterior), `inicio.md` y `recepcion.md` (guía impresa).
- Pruebas nuevas: `tests/test_guia_recepcion.py` (textos con los parámetros, PDF con y sin logo dañado, servicio), cuatro en `tests/test_importacion.py` (todo coincide tras importar, cambios y faltantes, sin importar, permisos y carpeta original intacta), y en las pruebas de pantallas (botón de la guía para Recepción, comparar desde la pestaña). **650 pruebas pasan.**

### Decisiones
- **Diferencia** = conviene revisar (falta el cliente, otro nombre/documento/estado/casillero, vence **antes** en el sistema nuevo). **Aviso** = cambio normal (vence **después** porque renovó en el sistema nuevo, documento «Sin documento» completado o pendiente). Los inscritos solo en el sistema nuevo se cuentan, pero no son diferencia.
- Solo el administrador compara (mismo permiso `importar_datos`). La guía no tiene datos de clientes, así que no se audita.
- Sin migración.

### Pendientes
- Huella dactilar: cuando el dueño compre un lector (revisar antes SDK para Windows 10/11 y que permita guardar plantillas en nuestra base). La especificación (sección 11) sigue vigente.
- Lista de verificación del dueño (sección 4 de `docs/PLAN_Y_PROMPTS.md`): la hace el dueño en el gimnasio.

## Cambiar casillero por código desde Casilleros ✅ (03/12/2026)

### Qué pidió el dueño
- Un cliente que alquila un casillero y luego quiere otro disponible: un botón en la pestaña Casilleros para reasignarlo por el código del cliente, parecido a «Asignar casillero por código del cliente…».

### Qué se hizo
- Botón grande **Cambiar casillero por código…** al lado del de asignar (`ui/casilleros.py`, `DialogoCambiarPorCodigo`). Se escribe el código (o el lector del carnet), muestra el casillero actual con su vencimiento y los libres de su zona; se escribe el número nuevo y avisa si es el mismo, de la otra zona, ocupado, en mantenimiento o inexistente.
- Usa el servicio existente `casilleros.cambiar` (permisos asignar + liberar, auditoría `casillero_trasladado`): conserva la fecha de vencimiento, **no cobra** ni imprime recibo, y deja libre el anterior.
- Lo común de los dos diálogos por código (buscar cliente, revisar número, libres de la zona) pasó a `_ClientePorCodigo`.
- Pruebas en `tests/test_ui_casillero_cambiar_por_codigo.py`. Ayuda de Casilleros actualizada. Versión **1.1.8**.

### Decisiones
- Sin cobro y sin clave de administrador, como el «Cambiar de casillero…» de la lista (el dueño lo eligió el 03/12).

## Mensualidad por mes calendario ✅ (03/12/2026)

### Qué pidió el dueño
- La mensualidad sumaba 30 días: quien pagaba el 03/12 vencía el 01/01 y perdía un día en los meses de 31. Debe vencer un día antes del mismo día del mes siguiente (03/12 → 02/01).

### Qué se hizo
- `servicios.pagos.calcular_fecha_fin`: los planes de **30 días o múltiplos** (60, 90, 180, 360) y el de **365/366** se cuentan en **meses calendario** (`meses_de_duracion`, `sumar_meses`). Si el día no existe en el mes de llegada (31/01, 30/01, 29/02), vence el **último día de ese mes**. Los demás planes (Semana 7, Quincena 15, Día 1…) siguen por días.
- Casilleros: el mismo cálculo (al asignar, renovar, mensualidad + casillero y la vista previa de la pantalla), porque el casillero por defecto cubre 30 días.
- La vista previa de la membresía y del casillero muestra la nueva fecha antes de guardar.
- Pruebas: `tests/test_pagos.py` (caso 03/12 → 02/01, meses de 30 y 31, febrero normal y bisiesto, 31/01, trimestre, semestre, año y renovaciones seguidas). Se ajustaron las pruebas que esperaban 30 días exactos.
- Ayuda (Pagos y Casilleros) y RN-03 de la especificación actualizadas. Versión **1.1.7**.

- **Plan sugerido Mensual para todos** (pedido del 03/12): `proponer_membresia` ya no repite el último plan del cliente (los vencidos e inactivos que pagaron Año seguían saliendo con Año); siempre propone Mensual y el plan solo cambia a mano. Prueba en `tests/test_plan_predeterminado.py`.
- **Pagar SOLO el casillero desde la ventana de la mensualidad** (pedido del 03/12): casilla «Pagar SOLO el casillero» en `DialogoMembresia` (Recepción F2, lista de Clientes y ficha; no en la inscripción). Apaga plan, fechas y precio de la mensualidad, cobra el valor del casillero, renueva el que tiene o asigna uno libre y saca su propio recibo. Servicio `casilleros.solo_casillero` (con clave de administrador para Recepción, auditado). Pruebas en `tests/test_mensualidad_casillero.py` y `tests/test_ui_mensualidad_casillero.py`.
- **Recibo de 21,5 × 9,5 cm** (pedido del 03/12: un tercio de hoja carta, 3 recibos por hoja): antes 14 × 10 cm. `reportes/recibo.py` con dos columnas: a la izquierda cliente, conceptos, método y quién atendió; a la derecha el número del recibo, la nueva vigencia y el valor. Se imprime igual en PDF y directo a la impresora (la hoja se pide a la impresora con ese tamaño exacto). Si trae muchos conceptos, la hoja crece lo justo.

### Decisiones
- Sin migración: las membresías y casilleros ya registrados conservan su fecha de vencimiento; el cambio aplica a los pagos nuevos.
- Una renovación por adelantado empieza el día siguiente al vencimiento y cubre otro mes (02/01 → del 03/01 al 02/02).

## Asignar casillero por código desde Casilleros ✅ (03/12/2026)

### Qué pidió el dueño
- Asignar un casillero a un cliente escribiendo su **código** desde la pestaña Casilleros, y que genere el **recibo** como cualquier otro pago.

### Qué había
- Ya se podía: seleccionar un casillero libre en la lista → **Asignar…** → escribir el código. Era poco visible (el botón se habilita solo con un casillero libre seleccionado).

### Qué se hizo
- Botón grande **Asignar casillero por código del cliente…** arriba de la lista (siempre habilitado con el permiso de asignar).
- `ui/casilleros.DialogoAsignarPorCodigo`: campo grande para el código (Enter busca; si hay varios deja elegir), muestra nombre y sexo, si está inactivo o ya tiene casillero, y los libres de su zona. Campo grande para el número (15 = 015) con aviso inmediato: libre (verde), fuera de zona, ocupado, mantenimiento o inexistente (rojo). Cobra el casillero (sugerido $1) con recibo a la impresora; no exige mensualidad. Recepción pide la clave de administrador para cobrar, como siempre.
- `servicios.casilleros.por_numero`: casillero por número con o sin ceros.
- Pruebas: `tests/test_ui_casillero_por_codigo.py`. Ayuda de Casilleros actualizada.
- Versión **1.1.6**, que incluye el recibo directo a la impresora (1.1.4) y el cambio de Invitados (1.1.5): un solo instalador.

## Invitados: pestaña de registro solo con el formulario ✅ (03/12/2026)

### Qué pidió el dueño
- En Invitados no hace falta tener a la vista la lista de todos los invitados: solo el cuadro para registrar (documento, nombre, teléfono, invitado por). La lista va en Reportes.

### Qué se hizo
- `ui/invitados.py`: la primera pestaña se llama **Registrar visita** y solo tiene el cuadro de registro (con el mensaje de resultado y los botones Limpiar / Registrar visita).
- Nueva `PestanaListaInvitados` con el buscador, **Ver visitas…** y la tabla. Va en **Reportes → Lista de invitados**; los reportes de antes quedan en **Reportes → Reportes por fechas**. La lista solo se carga al abrir Reportes (y se refresca si se registró una visita).
- La lista se ve con el permiso de registrar invitados (también Recepción); los reportes por fechas siguen con sus permisos.
- Ayuda de Invitados actualizada. Pruebas: `tests/test_ui_invitados.py`.
- Versión **1.1.5** (la 1.1.4 es la del recibo directo a la impresora).

## Recibo directo a la impresora ✅ (03/12/2026)

### Qué pidió el dueño
- Que el recibo generado al cobrar vaya **directo a la impresora**, sin abrir el PDF.
- Preguntó dónde se paga **solo el casillero** (no lo encontraba): ya existe en **Pagos → Pagar casillero…** y en la ficha → pestaña Casillero → Asignar/Renovar casillero. No se cambió.

### Qué se hizo
- `reportes/recibo_impresion.py`: `LienzoQt` traduce a QPainter las órdenes de reportlab que usa `recibo._dibujar`, así el papel sale igual al PDF (10 cm de alto, ancho media carta, logo). `imprimir_recibo` usa la impresora predeterminada de Windows (`QPrinterInfo.defaultPrinter`) con hoja del tamaño del recibo y sin márgenes. No se usa QtPdf (no viene en PySide6-Essentials) ni el visor de PDF de Windows.
- `servicios.pagos.imprimir_recibo`: imprime y registra la auditoría «recibo_impreso» (con el nombre de la impresora). `recibo.alto_recibo` mide el alto sin escribir archivos.
- `ui/pagos.abrir_recibo(..., imprimir=True)` al guardar: renovación, inscripción (mensualidad + casillero), saldo antiguo / otro concepto, asignar y renovar casillero (también «Pagar casillero…»). El PDF se sigue guardando en la carpeta de recibos. Si no hay impresora o no responde, avisa y abre el PDF. La casilla ahora dice «Imprimir el recibo al guardar». «Ver / imprimir recibo» sigue abriendo el PDF (para ver o reimprimir).
- Prueba de humo: paso «Recibo en impresora» (imprime a un PDF y dice cuál es la impresora predeterminada). Ayuda de Pagos y Casilleros actualizada.
- Pruebas: `tests/test_recibo_impresion.py` (tamaño, dibujo no volteado, logo, mensualidad + casillero, sin impresora, avisos en la interfaz).
- Versión **1.1.4**.

### Pendiente
- Probar con la impresora real del gimnasio. Si la impresora no acepta el tamaño de 10 cm, Windows lo imprime arriba de una hoja carta.
- Si el recibo debe salir en una impresora que no es la predeterminada, se puede agregar en Configuración la elección de impresora.

## Plan Mensual por defecto ✅ (02/12/2026)

### Qué pidió el dueño
- La mayoría de clientes inactivos aparecían con el plan **Año**. El plan por defecto para todos debe ser **Mensual**; otro plan solo se elige a mano.

### Causa
- Cuando el cliente no tenía un plan vendible (clientes nuevos o importados, cuyo plan «Programa anterior» no se vende), la lista quedaba en su primer elemento: en **Cambiar vigencia** la lista está en orden alfabético (primero «Año») y en **Renovar** por duración (primero «Semana»).

### Qué se hizo
- `servicios/planes.plan_predeterminado`: el plan activo llamado Mensual/Mes/Mensualidad (si no hay, uno activo de 30 días).
- `pagos.proponer_membresia`: último plan del cliente si sigue activo; si no, Mensual. Cubre Renovar, Pagar mensualidad e inscripción con mensualidad.
- `DialogoVigencia` (Cambiar vigencia) deja escogido Mensual (`clientes.plan_predeterminado`).
- Migración **0012** (solo datos): las membresías con plan Año creadas por Cambiar vigencia (precio $0, nota «Vigencia asignada por el administrador», sin pagos) pasan a Mensual. Fechas iguales; las pagadas no se tocan; una línea en la auditoría con los códigos. La copia de seguridad cifrada se hace al cerrar la versión anterior antes de instalar.
- Ayuda de Clientes y Pagos actualizada. Pruebas: `tests/test_plan_predeterminado.py`.
- Versión **1.1.3**.

### Pendiente
- Si quedan clientes con Año que sí pagaron ese plan, se dejan como están (no se puede saber si fue a propósito).

## Renovar siempre con clave de administrador, también desde la lista de Clientes ✅ (02/12/2026)

### Qué pidió el dueño
- En Recepción se puede ver la información del cliente libremente, pero **renovar** debe pedir la clave de un administrador; el botón sigue visible.
- Poder renovar también desde la pestaña Clientes. Renovar con clave en todas las pestañas donde aparece: Recepción, Clientes y Asistencia.
- Reactivar clientes, libre.

### Cómo estaba
- «Renovar ahora (F2)» abría la ventana sin pedir nada; la clave se pedía solo al guardar y solo al usuario de Recepción. Con un usuario administrador no se pedía nunca.

### Qué se hizo
- `ui/pagos.renovar_con_clave`: pide la clave (`pedir_clave_siempre`, autorización «pago», un uso) **antes** de abrir la ventana de renovar, a todos los roles. La misma clave sirve para el cobro; si se cancela la ventana, la clave se revoca.
- La usan Recepción (botón y F2), la ficha (Renovar membresía / Pagar mensualidad) y la lista de Clientes.
- Lista de Clientes: botón grande **Renovar membresía (Ctrl+R)** junto a «Ver ficha» y opción en el clic derecho, para el cliente seleccionado (no para inactivos).
- Ajuste del dueño (02/12, mismo día): **reactivar un cliente es libre** (sin clave, también Recepción: F5, ficha, clic derecho en la lista, reinscripción). Lo que pide la clave es el cobro de la mensualidad que sigue. Inactivar sigue siendo solo del administrador. El servicio `clientes.activar` ya no exige la autorización «activacion».
- La pestaña **Asistencia → Registrar ingreso** usa la misma tarjeta de Recepción, así que Renovar (F2) también pide la clave ahí (con prueba).
- La inscripción no cambia (ya pedía su clave). Ayuda actualizada (Recepción, Clientes, Pagos).
- Pruebas: `tests/test_renovar_con_clave.py`.
- Versión **1.1.2**.


## Instalador: versión 1.1.0 visible y aviso de instalador viejo ✅ (02/12/2026)

### Qué pasó
- El dueño instaló el 02/12 «el instalador nuevo» y no vio los cambios del 27/11. En su PC, `C:\Program Files\Enforma\_internal\migraciones\versions` llegaba solo hasta `0009`: se instaló un instalador **anterior** (sin las migraciones 0010 y 0011). El código en `main` sí tenía todo.
- Causa de raíz: todos los instaladores se llamaban igual (`Enforma-Instalador-1.0.0`, mismo nombre de artifact y de archivo) y la versión nunca cambiaba, así que era imposible distinguir uno viejo de uno nuevo, ni en Descargas ni en el programa.

### Qué se hizo
- Versión **1.1.0** (`gimnasio/__init__.py` y `enforma.iss`; una prueba exige que coincidan).
- `gimnasio/version.py`: la versión visible lleva la fecha (hora de Colombia) y el commit de la construcción, p. ej. `1.1.0 (02/12/2026 · 2f3e216)`. El workflow y `construir.bat` escriben `gimnasio/compilacion.txt` (no se sube al repo) y PyInstaller lo empaqueta. Se ve en el inicio de sesión, la barra de estado, el diagnóstico, la prueba de humo y el registro de arranque.
- El artifact del workflow ahora se llama `Enforma-Instalador-<versión>-<aaaa-mm-dd>-<commit>`.
- El instalador avisa (y por defecto no sigue) si la versión instalada es más nueva que la que se intenta instalar.

### Para las próximas entregas
- **Subir `__version__` en cada entrega** (y el `#define Version` de `enforma.iss`).

## Pantallas que quedaban cortadas y casillero a $1 ✅ (27/11/2026)

### Qué se hizo
- Configuración, Reportes y Copias de seguridad (y Casilleros, Pagos, Asistencia) quedaban cortadas abajo y a la derecha en un portátil. Causa: el área desplazable de cada módulo dejaba la pantalla mucho más ancha que lo visible (Reportes llegaba a 1.786 px) y los botones del final quedaban escondidos.
- Nueva `AreaPantalla` (ui/comunes.py): la pantalla ocupa exactamente lo visible; solo si de verdad no cabe crece hasta su mínimo y aparecen las barras.
- Filas de filtros y botones demasiado anchas partidas en dos: Casilleros (búsqueda / filtros / acciones del administrador), Auditoría, Pagos → Consultar pagos e Historial de asistencia. Todos los módulos caben en 1093 × 614 (1366 × 768 al 125 %).
- Precio sugerido del casillero: por defecto $1 (como los planes). Migración `0011` cambia a $1 las bases que lo tenían guardado en $0; si el administrador puso otro precio, no se toca.
- Pruebas: `test_precio_casillero.py` y dos pruebas nuevas en `test_ui_pantallas_pequenas.py`.

## Clientes solo con clave, también para el administrador ✅ (27/11/2026)
- Pedido del dueño: «la pestaña de clientes tiene información confidencial, prefiero tenerla bajo uso con clave». Elegido: pedirla **cada vez que se entra**, igual que Pagos.
- El módulo Clientes arranca con un candado para todos; pide usuario y clave de un administrador (`PARA_MODULO_CLIENTES`, vale 12 h o hasta salir) y al salir se bloquea, se olvida la autorización y se borra la lista. Mientras está bloqueado no se consulta nada (tampoco al ordenar ni con Ctrl+N / Ctrl+F).
- La regla también está en el servicio: `clientes.buscar` y `clientes.resumen` exigen esa autorización a Recepción. Para el administrador es un bloqueo de pantalla (como en Pagos).
- La búsqueda Ctrl+K de la barra superior pide la clave cada vez (salvo dentro de Clientes ya desbloqueado); la autorización se revoca tras buscar.
- Decisión: Recepción no cambia. `buscar_rapido` (búsqueda manual de Recepción, invitados, casilleros, pagos) y la ficha con F4 siguen sin clave nueva, para no agregar pasos a los recepcionistas.
- `scripts/medir_pantallas.py` da la clave por escrita también para Clientes. Medido con 12.000 clientes: Clientes abre en ~110 ms.

## Recepción más sencilla y solo pagos completos ✅ (27/11/2026)
Pedido del dueño (la usarán personas mayores): Recepción lo más directa posible.
- **Sin lista lateral:** se quitó el historial de ingresos de hoy del lado derecho; la tarjeta ocupa todo el ancho. Queda solo "Hoy: N asistentes" arriba a la derecha. La lista está en Asistencia.
- **Botones grandes para los atajos:** "Registrar (Enter)" y "Buscar por nombre o cédula (F6)" bajo el campo de código, "Pantalla completa (F11)" junto al título y "A− / A+" para la letra. Ningún botón toma el foco: el lector sigue escribiendo en el campo. Los botones de la tarjeta son más grandes y se acomodan sin huecos.
- **Botón "Activar cliente (F5)"** junto a "Ingreso autorizado" y "Ver ficha", solo cuando la tarjeta dice CLIENTE INACTIVO (un cliente con membresía vencida sigue activo y usa Renovar). Recepción escribe la clave de un administrador (autorización nueva `activacion`, 2 usos / 20 min): activa al cliente y abre Renovar membresía con la misma clave; al guardar el pago el ingreso pasa a permitido. Si cancela el cobro, la autorización se revoca y el cliente queda activo. `ServicioClientes.activar` acepta la autorización (el admin sigue sin clave) y deja `operacion_autorizada` en la auditoría.
- **Sin abonos (decisión del dueño):** solo se registran membresías pagadas completas y por adelantado. Se quitó "Registrar sin pago"; el monto queda fijo en el precio del plan (o el precio con descuento del admin). El servicio lo exige: `registrar_membresia` rechaza membresías sin pago o con pago distinto al precio, y el pago de un saldo antiguo debe ser por el saldo completo. "Registrar abono…" de la ficha pasó a "Pagar saldo pendiente…" y solo aparece si hay saldo de antes. El reporte de morosos y el aviso amarillo de saldo siguen para esos saldos antiguos.
- `scripts/seed_datos.py` ya no crea abonos; la prueba de humo del .exe paga completo. Ayuda actualizada (Recepción, Pagos, Clientes, Usuarios, Reportes).
- Pruebas: helper `dejar_saldo_antiguo` (simula saldos de antes) y casos nuevos de botones, activar y solo pago completo. Total: 548 pasan (6 omitidas fuera de Windows).
- Capturas en `/mnt/project-files/recepcion_simple/`.

## Asistencia: registrar por código y todo por cliente ✅ (27/11/2026)

### Qué se hizo
- La pantalla **Asistencia** ahora tiene tres pestañas: **Registrar ingreso**, **Historial del cliente** y **Reportes del cliente**.
- **Registrar ingreso**: campo de código con la misma lógica y tarjeta de Recepción (semáforo verde/amarillo/rojo, aviso de ingreso duplicado con Enter/Esc, F2 Renovar, F3 Autorizar, F4 Ficha, F6 búsqueda por documento o nombre). Es una subclase de `PantallaRecepcion` (`PestanaIngreso`) que oculta el listado del día, para no duplicar código.
- **Nada se carga al abrir**: se quitó la consulta automática; el historial y los reportes salen solo al pulsar Consultar/Generar (o Enter).
- **Historial y reportes de un solo cliente**: piden el código (si falta, avisa). "Todo el historial" viene marcado; el administrador puede elegir Desde/Hasta. Exportar a Excel/PDF e imprimir siguen.
- Se quitó el botón "Registrar ingreso manual…" que llevaba a Recepción (ahora la búsqueda F6 está en la misma pestaña).
- Ayuda `ayuda/asistencia.md` reescrita para las tres pestañas.

### Decisiones
- "Por usuario" = por cada cliente (confirmado por el dueño).
- Los reportes de todos los clientes (del día, rango, franja horaria, ranking, ausentes) salen de esta pantalla; siguen en el módulo **Reportes**.
- Recepción puede generar el reporte de un cliente (antes solo el del día), siempre con todo su historial; es la misma información que ya podía consultar en el historial. El servicio lo valida (`ServicioAsistencia.reporte`).

### Pendientes
- Ninguno.

## Zonas de los casilleros del gimnasio ✅ (27/11/2026)
- Distribución pedida por el dueño (casilleros del 1 al 411): **mujeres** 1–49 y 276–294; **hombres** 50–110, 251–275 y 307–328; **mixtos** el resto (111–250, 295–306 y 329–411). Está en `servicios/zonas_casilleros.py` (68 de mujeres, 108 de hombres, 235 mixtos).
- **Instalación nueva:** al arrancar, si la base no tiene casilleros, se crean los 411 (`001`–`411`) con su zona (`ServicioCasilleros.crear_catalogo_gimnasio`, auditado).
- **Bases existentes:** la migración `0010` (solo datos) corrige una vez la zona de los casilleros 1–411 (sea «15» o «015»), crea los que falten y deja un registro en la auditoría. No libera a nadie ni cambia el estado (mantenimiento se respeta). Una base sin casilleros no se toca. Después, el administrador puede cambiar la zona de uno a mano.
- **Importación del programa anterior:** la zona sale de la distribución del gimnasio; el campo SEX del ENCASI solo se usa para casilleros por encima del 411.
- **Al asignar** se sigue bloqueando la zona que no corresponde al sexo del cliente (como antes).
- **Decisión del dueño (opción A):** quien ya ocupaba un casillero de la otra zona lo conserva; la lista de Casilleros pone la zona en rojo y hay un filtro de situación «Ocupado fuera de su zona» para cambiarlo cuando quieran.
- `seed_datos.py` crea ahora los 411 casilleros con la distribución real.
- Pruebas: `tests/test_zonas_casilleros.py` (bordes de los rangos, instalación nueva, migración sobre una base 0009, asignación por sexo y aviso fuera de zona).
## Arreglo: la aplicación se congelaba al cambiar de módulo ✅ (27/11/2026)
- **Síntoma (probando con los datos importados):** al pasar entre Pagos, Asistencia, Casilleros e Invitados la ventana dejaba de responder durante muchos segundos.
- **Causa:** todas las tablas usaban el modo de Qt «ajustar columnas al contenido». En una tabla visible, cada celda que se escribe vuelve a medir hasta 1.000 filas de todas las columnas; al **volver a llenar** una tabla que ya tenía filas (lo que pasa cada vez que se regresa a un módulo) el costo se dispara: 300 filas × 9 columnas tardaban más de un minuto. No era la base de datos: las consultas tardan menos de 30 ms.
- **Arreglo:** `ui/comunes.py` → la tabla (`Tabla`, creada con `tabla()`) usa columnas de ancho normal y hace **un solo ajuste al contenido** cuando termina el llenado. Además, ahora el usuario puede ensanchar una columna con el ratón. Las columnas que se estiran (p. ej. la lista de Recepción) no cambian.
- **Medido** con `scripts/medir_pantallas.py` (nuevo) sobre el seed de 12.000 clientes y 411 casilleros, segunda vuelta por todos los módulos:

  | Módulo | Antes | Ahora |
  |---|---|---|
  | Asistencia | 62 s | 55 ms |
  | Casilleros | 56 s | 68 ms |
  | Invitados | 26 s | 36 ms |
  | Pagos | 25 s | 58 ms |
  | Los demás | < 0,1 s | < 0,1 s |

- Pruebas nuevas en `tests/test_ui_tablas.py` (la de rapidez se queda colgada con el código anterior).

## Pagos solo con clave, también para el administrador ✅ (27/11/2026)
- Pedido del dueño: «que el menú de pagos solo se acceda con clave, que no sea visible a cualquiera». El módulo Pagos ahora arranca bloqueado para todos y pide usuario y clave de un administrador cada vez que se entra (`pedir_clave_siempre`); al salir se vuelve a bloquear.
- En la ficha del cliente, la pestaña Pagos muestra un candado hasta que se escribe la clave (vale mientras esa ficha esté abierta).
- Decisión: para el administrador es un bloqueo de pantalla (cuida la sesión abierta); los servicios siguen exigiendo la autorización solo a Recepción, así los reportes del administrador no cambian.

## Arreglos tras probar el instalador en un portátil ✅ (27/11/2026)
- **Pantallas cortadas:** la ventana principal pedía un mínimo de casi 2.000 px de ancho (las filas de botones y filtros de Casilleros, Configuración, Asistencia y Pagos), así que en un portátil o con escalado de Windows quedaba "mocha". Ahora cada pantalla del menú va dentro de un área con barras de desplazamiento (`PilaPantallas` en `ui/comunes.py`; `currentWidget()` sigue devolviendo la pantalla), la ventana se ajusta al área disponible y todo diálogo que no quepa se reduce y se mueve dentro de la pantalla (`FiltroAjusteDialogos`, instalado en la aplicación). Mínimo de la ventana con todos los módulos: 566 × 181. Recepción: textos de la tarjeta con salto de línea y panel lateral flexible (300–520 px).
- **F2 / Renovar en Recepción:** antes solo funcionaba con tarjeta roja. Ahora renueva al cliente activo que esté en la tarjeta (también por adelantado; tras guardar se ve la nueva vigencia sin registrar otro ingreso). Sin cliente, un aviso explica qué hacer.
- **Pago desde la ficha:** el usuario cobró con "Registrar otro pago…" (concepto Otro), que no toca la vigencia. La pestaña Pagos ahora tiene **Pagar mensualidad…** (abre Renovar membresía) y **Otro concepto (no es mensualidad)…**, cuyo diálogo avisa que no cambia la vigencia. El recibo de otro concepto dice la vigencia actual (`DatosRecibo.vigente_hasta`).
- **Recibo:** 10 cm de alto (ancho de media carta), solo el logo en el encabezado (el nombre en texto solo si no hay logo), código y documento en un renglón, valor de la membresía y saldo a la derecha del total. Si un recibo no cabe (muchos conceptos), la hoja crece lo justo.
- **Planes:** con datos importados no había planes activos (solo «Programa anterior», inactivo) y Renovar no dejaba cobrar. Al arrancar, si no hay ningún plan activo para vender, se crean o activan Mensual (30), Quincena (15), Trimestre (90), Semestre (180), Año (365) y Semana (7) con **precio $1** (decisión del gimnasio: importa qué plan eligió). Un plan a $0 no se puede vender y el diálogo lo dice. Se probó que renovar sobre una membresía del programa anterior empieza el día siguiente a su fin.
- Pruebas nuevas: `tests/test_ui_pantallas_pequenas.py` y casos en `test_pagos.py` y `test_ui_recepcion.py`.

## Fase 10 — Importar datos del programa anterior ✅ (26/11/2026)

### Qué se encontró
El programa actual es un desarrollo propio en **dBase III** (MS-DOS, desde 1999), que se abre con `gDBASE.EXE`. Los datos están en la carpeta `DB3` en tablas `.DBF`: `ENCLIE` (clientes, «APELLIDOS*NOMBRES», SEX H/M, ACT, FCHAINI/FCHAFIN), `ENPAGO` (pagos del año, con valores de relleno de $1.000), `ENASIS` (asistencias con franja M/T/N, sin hora), `ENCASI` (casilleros por sexo, ocupados con fecha de fin) y `ENHUES` (invitados con contador y fechas de primera y última visita). Con los datos reales (26/11/2026): 8.983 clientes (1.547 activos, 88 al día), 10.358 asistencias, 411 casilleros (183 ocupados) y 10.136 invitados.

### Qué se hizo
- **Lector de .DBF** propio y de solo lectura (`importacion/dbf.py`, sin dependencias nuevas; textos en cp850; salta registros borrados).
- **Limpieza y mapeo** (`importacion/programa_anterior.py`): código = IDCLIE con ceros (245 → `000245`); nombres y apellidos separados por el `*` y en mayúscula inicial; SEX H→M, M→F, otro→O; documento solo dígitos (5 a 11); teléfono y acudiente como contactos; nacimiento solo si es creíble. La vigencia es la fecha de fin del cliente o la mensualidad más lejana de `ENPAGO`; fechas imposibles (año 3024, 7026…) se anotan y se ignoran. Cada problema queda con archivo, registro, código, qué pasó y qué se hizo.
- **Servicio** `ServicioImportacion` (permiso nuevo `importar_datos`, solo admin): copia los `.DBF` a `<datos>/importaciones/<fecha_hora>/origen/` y lee la copia; **modo prueba** = todo en una transacción que se deshace; **importación real** solo una vez (`config.importacion_programa_anterior`), con **copia de seguridad previa obligatoria** (si falla no se importa nada), en una sola transacción y con auditoría `importacion_programa_anterior` (solo cantidades). Siempre deja `informe_prueba.xlsx` o `informe_importacion.xlsx` (hojas Resumen y Problemas).
- Qué crea: clientes (activos e inactivos) con contactos; una membresía del plan inactivo **«Programa anterior»** con precio 0 y sin pagos; asistencias con hora aproximada (7:00, 15:00, 19:00); casilleros con zona y asignaciones con su vencimiento; invitados con la primera y la última visita como visitas. El consecutivo de códigos sigue después del más alto. No pisa códigos, documentos, invitados ni casilleros que ya existan: los anota y sigue.
- **Migración `0009`:** `invitados.visitas_anteriores` (visitas del programa anterior sin fecha). Se suma al total y a la lista de invitados; no cuenta para el límite del mes.
- **Tipo de documento «SD — Sin documento (pendiente)»** para clientes sin cédula, con cédula inválida o repetida (documento `SD` + código). Recepción puede seguir editando sus contactos; no se puede usar para inscribir y en el formulario solo aparece en clientes que ya lo tienen.
- **Pantalla:** Configuración → **Importar datos** (elegir carpeta, Probar sin guardar, Importar de verdad, Abrir informe). Ayuda de Configuración actualizada.
- **Script** `scripts/importar_programa_anterior.py` para ensayar en una base aparte.
- 12 pruebas nuevas con `.DBF` inventados (`tests/test_importacion.py`, `tests/test_ui_importacion.py`). Total: 522 pasan (6 omitidas fuera de Windows).
- Con los datos reales en una base de prueba: la importación tarda unos 3 s y la búsqueda más lenta queda en 25 ms (meta < 200 ms).

### Decisiones
- Aprobado por el dueño: importar **todos** los clientes (activos e inactivos) para que un cliente que vuelva conserve su número; vigencia sin valor en caja; asistencias con hora aproximada; casilleros e invitados; **no** se importan pagos, datos de salud ni medidas.
- Documento repetido: lo conserva el cliente activo (o el de vencimiento más reciente); el otro queda «Sin documento» y se avisa en el informe para revisar si es la misma persona.
- Se importan todos los casilleros ocupados con su fecha (los vencidos salen en «Sugeridos para liberar»).
- Excepción a RN-10: `visitas_anteriores` es un número fijo histórico, no un contador.

### Corrección (27/11/2026, probando en el PC del dueño)
- El botón **Elegir carpeta…** quedaba fuera de la vista a la derecha del campo: ahora va a la izquierda.
- Una ruta pegada con «Copiar como ruta» de Windows (entre comillas) daba «la carpeta no existe»: `limpiar_ruta` quita comillas y espacios, y si pegan la ruta de un archivo usa su carpeta. 3 pruebas más.

### Pendientes
- En el PC del gimnasio: configurar la contraseña de las copias, **Probar sin guardar**, revisar la hoja Problemas e **Importar de verdad** una vez instalado el programa (Fase 11).
- Después de importar: completar los ~890 clientes «Sin documento» a medida que vengan y revisar los ~160 documentos repetidos. Muchos clientes figuran activos pero vencidos (el programa viejo no los inactivaba).
- Usar el sistema en paralelo 1 a 2 semanas antes de dejar el anterior.

## Pagos e inscripciones solo con clave de administrador ✅ (26/11/2026)

### Qué se hizo
- **`servicios/autorizaciones.py`** (`ServicioAutorizaciones`): `autorizar` comprueba usuario y contraseña de un administrador activo (con `verificar_administrador`: los fallos cuentan para el bloqueo y quedan en la auditoría) y entrega una `Autorizacion` que vive solo en memoria, vence y tiene usos limitados: **pago** (1 cobro, 10 min), **inscripción** (inscribir + su primer cobro, 20 min) y **módulo Pagos** (mientras la pantalla esté abierta). `verificar` se llama antes de guardar y `gastar` después de confirmar: si la operación falla por otra causa la clave sigue sirviendo. Una autorización solo la puede usar el usuario que la pidió.
- **Servicios protegidos** (Recepción sin autorización recibe `ErrorAutorizacion`; el administrador no la necesita): `registrar_membresia`, `registrar_pago`, `asignar`/`renovar` casillero **con cobro**, `mensualidad_con_casillero`, `clientes.registrar`, `cierre_caja`, `consultar_pagos` y `exportar_consulta`. Auditoría nueva: `autorizacion_admin` (quién autorizó y para quién) y `operacion_autorizada` (en la misma transacción de cada cobro o inscripción).
- **Pantallas:** ventana "Clave de administrador" (`ui/autorizacion.py`). Se pide al guardar en renovar/registrar membresía (ficha, Ctrl+R, F2), abonos y otros pagos, asignar/renovar casillero con cobro, "Pagar casillero…" e inscripción (una sola vez para inscribir y cobrar). El módulo **Pagos** queda bloqueado para Recepción: al entrar pide la clave y al salir se vuelve a bloquear.
- El reporte **Cierre de caja** ya no aparece para Recepción en Reportes (lo ve en Pagos con la clave).
- Ayuda (Pagos, Clientes, Recepción, Usuarios) y tabla de permisos de la especificación actualizadas.
- 13 pruebas nuevas con la clave de verdad (`tests/test_autorizaciones.py`, marca `clave_admin_real`); las demás pruebas simulan la clave con un fixture de `conftest.py`. Total: 509 pasan.

### Decisiones
- La clave se pide **cada vez** (elegido por el dueño), con el usuario y la contraseña de cada administrador para saber quién autorizó.
- Asignar o renovar un casillero **sin cobro**, liberar casilleros, registrar ingresos e invitados siguen sin clave.
- El borrado de pagos antiguos sigue igual: solo administrador y con su clave aparte.

### Pendientes
- Ninguno de esta parte.

## Casillero al inscribir y mensualidad + casillero en un solo recibo ✅ (26/11/2026)

### Qué se hizo
- **Migración `0008`:** el índice único de `pagos` pasa de `consecutivo` a `(consecutivo, concepto)`, así un recibo puede tener un renglón de mensualidad y uno de casillero con el mismo número. Dos recibos distintos nunca comparten número.
- **Servicio** (`ServicioCasilleros.mensualidad_con_casillero`): registra la membresía con su pago y asigna (casillero libre elegido a mano) o renueva el casillero del cliente, con el pago del casillero en el **mismo recibo** (mismo consecutivo, método y referencia). Todo en una transacción: si algo falla no queda nada ni se gasta el número. Para eso `ServicioPagos.membresia_en_sesion` y `ServicioCasilleros._asignar_en_sesion/_renovar_en_sesion` trabajan dentro de una sesión abierta.
- **Recibo:** `datos_recibo` junta todos los pagos con el mismo número (mensualidad primero). El PDF muestra cada concepto con su valor y el **TOTAL PAGADO**; un renglón anulado sale marcado y no suma. Solo casillero sigue con su propio recibo y el siguiente consecutivo.
- **Inscripción:** el formulario de cliente nuevo pregunta **¿Desea casillero?**. Al guardar se abre el cobro de la mensualidad ("Inscripción: pagar mensualidad") con el casillero marcado si lo quiso. No se abre si el cliente (reactivado) ya está al día y no pidió casillero.
- **Renovar membresía** (ficha, Ctrl+R y F2 en Recepción): sección **Pagar también el casillero (en el mismo recibo)**; renueva el que tiene o deja elegir uno libre de su zona.
- **Pantalla Pagos:** botón **Pagar casillero…**: busca el cliente y abre asignar o renovar con el cobro marcado (recibo propio).
- Ayuda de Clientes, Pagos y Casilleros y RF-P4 actualizados.
- 12 pruebas nuevas (servicio y pantallas). Total: 478 pasan.

### Decisiones
- El casillero siempre se elige a mano entre los libres de la zona del cliente.
- Mensualidad + casillero juntos = un recibo, un número; solo casillero = recibo propio con el siguiente número.
- Los pagos se siguen anulando uno por uno: anular el casillero de un recibo combinado deja válida la mensualidad.
- En Qt, conectar señales a un `lambda` que captura `self` hacía fallar el cierre del programa en las pruebas: se usa un método.

### Pendientes
- Ninguno de esta parte.

## Mejora — Consultar pagos y borrar pagos antiguos ✅ (26/11/2026)

Pedido del dueño: en el menú Pagos, consultas por cliente y por fecha de pago, y poder borrar pagos hasta una fecha que él elija, protegido con una clave de seguridad que solo él conozca.

### Qué se hizo
- **Pantalla Pagos con pestañas:** "Cierre de caja" (lo de antes), "Consultar pagos" y "Borrar pagos antiguos" (esta última solo para el administrador).
- **Consultar pagos** (`ServicioPagos.consultar_pagos` / `exportar_consulta`): filtros por cliente (código, nombre o documento), rango de fechas de pago o todas, método, concepto y usuario. Muestra total y cantidad de válidos; los anulados se ven en rojo pero no suman. Hasta 5.000 filas en pantalla (avisa si hay más; la exportación trae todo). Exporta a Excel y PDF (auditoría `pagos_exportados`) y abre el recibo del pago elegido. Recepción solo puede consultar los pagos de un cliente; las consultas generales piden el permiso de reportes.
- **Borrar pagos antiguos** (`servicios/depuracion.py`, permiso nuevo `depurar_pagos`, solo admin):
  - **Clave de seguridad** propia del apartado, guardada con argon2 en `config` (`depuracion_clave_hash`). La primera vez se crea con la contraseña del administrador; para cambiarla hace falta la clave actual. Debe ser distinta de la contraseña de inicio de sesión. 5 intentos fallidos bloquean 15 minutos; cada intento fallido queda en la auditoría. La clave solo vive en memoria mientras el apartado está abierto: al cambiar de pestaña o de módulo se vuelve a pedir.
  - El administrador elige la fecha de corte (anterior a hoy), ve **qué se borraría** (pagos, monto, membresías, periodo, pagos conservados), escribe el **motivo** y confirma.
  - Antes de borrar, siempre: **Excel** con todo lo que se quita en `<datos>/depuraciones/` y **copia de seguridad cifrada**. Si la copia falla, no se borra nada.
  - Reglas: se borran los pagos (válidos y anulados) hasta el final del día de corte y las membresías terminadas cuyos pagos se borran completos. **Nunca** se borra la última membresía de cada cliente ni sus pagos, ni una membresía con pagos posteriores al corte, así que la vigencia y el saldo de los clientes no cambian. Las membresías sin pagos se conservan.
  - La numeración de recibos **no se reutiliza**: antes de borrar se fija `recibo_siguiente` al mayor consecutivo + 1.
  - Todo en una transacción y en la auditoría (`pagos_depurados`: corte, motivo, cantidades, total, rutas del Excel y de la copia, siguiente recibo). La auditoría no se borra.
- Ayuda de Pagos actualizada.
- 16 pruebas nuevas (483 en total junto con las Fases 11 y la mejora de clientes; 6 omitidas fuera de Windows): consultas por cliente, fecha y método, permisos de Recepción, anulados, límite, exportación, clave de seguridad (crear, cambiar, bloqueo), borrado con vigencia/saldo/consecutivo intactos, última membresía conservada, exigencias (admin, clave, fecha, motivo) y copia fallida sin borrar; y las pantallas.

### Decisiones
- **Excepción a RN-07** aprobada por el dueño: los pagos y membresías se siguen anulando (no borrando) en la operación diaria; el único borrado posible es esta depuración por fecha, protegida con clave, con copia y Excel previos y registrada en la auditoría.
- Capturas en `/mnt/project-files/pagos_consultas/`.

### Pendientes
- Ninguno conocido. Con 100.000 pagos la base pesa 60 MB y el cierre de caja tarda 6,5 ms, así que el borrado es para orden, no por rendimiento.

## Clientes: códigos, vigencia a mano y clientes al día ✅ (26/11/2026)

### Qué se hizo
- **Código consecutivo + manual** (`servicios/clientes.py`): el formulario sugiere el consecutivo guardado en el parámetro `codigo_siguiente` (tabla `config`, sin migración). Al usarlo, el consecutivo avanza; los códigos ya usados se saltan. Solo el administrador puede escribir otro código (p. ej. 005000 para un cliente antiguo): no mueve el consecutivo, así que el siguiente cliente nuevo sigue en el orden normal. Con el parámetro en 0 se sigue después del código más alto (bases existentes); el primer código manual fija el consecutivo para que no lo arrastre.
- **Cambiar código** (`cambiar_codigo`, solo admin): desde Modificar datos. Debe estar libre; el código viejo deja de funcionar y queda en la auditoría (`cliente_codigo_cambiado`, antes/después).
- **Un cliente, un código:** inscribir un documento ya registrado lanza `ErrorDocumentoRegistrado` con nombre, código y estado. El formulario avisa, abre la ficha y, si estaba inactivo y es admin, lo reactiva con su código antiguo (Recepción debe pedírselo al admin).
- **Cambiar vigencia a mano** (`cambiar_vigencia`, solo admin, botón en la ficha): ajusta la fecha fin de la última membresía activa (alargar o acortar, no antes del inicio), con motivo obligatorio. Sin membresías, pide plan y crea una sin cobro. Auditoría `cliente_vigencia_cambiada` con fechas y motivo. Es la excepción a RN-03.
- **Clientes al día:** barra de totales en Clientes (Al día = vigentes + por vencer, Por vencer, Vencidos, Sin membresía, Inactivos, Total; cada uno filtra la lista) con `ServicioClientes.resumen` (una sola consulta, ~50 ms con 12.000 clientes) y filtro de vigencia "Al día".
- Búsqueda por nombre o cédula para quien no recuerda su código: ya existía; se documentó en la ayuda.
- Ayuda (Clientes y Configuración) y RN-01/RN-03 de la especificación actualizadas.
- 18 pruebas nuevas (servicio y pantallas). Total: 441 pasan. Búsquedas con 12.000 clientes: peor 77 ms (meta < 200 ms).

### Decisiones
- El consecutivo vive en `config` y no en una tabla nueva: no hace falta migración.
- Asignar código manual, cambiar código y cambiar vigencia son solo del administrador (permiso `MODIFICAR_CLIENTE_COMPLETO`).
- Cambiar la vigencia no crea pagos ni cambia el precio pactado; la auditoría guarda la historia.

### Pendientes
- Casillero al inscribir y pago de casillero desde Pagos (pedido nuevo, PR aparte).

## Fase 11 — Instalador y puesta en marcha ✅ (26/11/2026)

> La Fase 10 (importar datos del software actual) se saltó por ahora: el dueño todavía no tiene las exportaciones. El carnet con QR también sigue pendiente.

### Qué se hizo
- **Rutas dentro del ejecutable** (`gimnasio/rutas.py`): migraciones, ayuda, sonido, ícono y logo se buscan en la carpeta interna de PyInstaller (`sys._MEIPASS`) o en el proyecto. `db/migraciones.py` ya no lee `alembic.ini` (tiene tildes y en Windows Python lo leería con la codificación del sistema; con `LANG=C` el .exe fallaba al migrar). `alembic.ini` sigue para la línea de comandos.
- **PyInstaller** (`empaquetado/enforma.spec`): modo carpeta (arranca rápido y menos falsos positivos de antivirus), sin consola, sin UPX, ícono y propiedades del .exe con la versión. Incluye migraciones, ayuda, recursos, `tzdata`, fuentes de reportlab y los submódulos de Alembic/SQLAlchemy que las migraciones importan en tiempo de ejecución. Nuevo `gimnasio/__main__.py` como punto de entrada.
- **Instalador Inno Setup** (`empaquetado/enforma.iss`, en español): `C:\Program Files\Enforma`, accesos directos en el menú Inicio (Enforma, Manual de instalación y respaldo, Diagnóstico de Enforma, Desinstalar) y en el escritorio (opcional), pide cerrar Enforma si está abierto (`AppMutex`), al actualizar borra solo `_internal` de la versión anterior, abre Enforma al final con el usuario que instaló (no como administrador) y el desinstalador avisa que los datos no se borran. `AppId` fijo para que las versiones nuevas actualicen la misma instalación.
- **Datos fuera de la instalación:** siguen en `%APPDATA%\Enforma` (Fase 0). Instalar, actualizar o desinstalar nunca los toca (probado en el workflow).
- **Instancia única** (`ui/instancia.py`): candado `QLockFile` en la carpeta de datos + canal `QLocalServer`. Una segunda copia avisa a la abierta, que trae al frente su ventana (inicio de sesión o principal, también si estaba minimizada) y se cierra. Un candado de un programa que se cerró mal se libera solo. En Windows crea el mutex `EnformaGimnasioAplicacion` que usa el instalador.
- **Ícono y logo** a partir del logo del gimnasio que envió el dueño: `recursos/enforma.ico` (16 a 256 px, "en" con la figura en blanco sobre el azul del logo), ventana y barra de tareas (con `AppUserModelID` propio). `recursos/logo_enforma.png` es el **logo por defecto de los recibos** si el admin nunca eligió otro; si lo quita, no hay logo.
- **Versión 1.0.0** en `gimnasio/__init__.py` (única fuente: `pyproject.toml` la lee de ahí). Se ve en el inicio de sesión y en la barra de estado.
- **Registro de errores** (`gimnasio/registro.py`): `<datos>/logs/enforma.log` (1 MB × 5, rota solo) con arranque, versión, migraciones, copias y errores inesperados (tipo, mensaje recortado y archivo/línea del código, **sin variables ni datos de clientes**); `fallos.log` con `faulthandler` para caídas dentro de Qt. Un error no atrapado muestra un mensaje en lugar de cerrar el programa sin decir nada. Si la base no se puede preparar, avisa y no abre.
- **Diagnóstico** (`gimnasio/diagnostico.py`, `Enforma.exe --diagnostico`, acceso directo en el menú Inicio y `scripts/diagnostico.py`): versión, archivos del programa, zona horaria, carpeta de datos, base (integridad y esquema), **prueba real de DPAPI**, contraseña de copias guardada y protegida, y verificación de la última copia en una carpeta temporal. Guarda el informe en `logs/diagnostico.txt`. `verificar_backup.py` comparte sus funciones.
- **Prueba de humo** (`gimnasio/prueba_humo.py`, `Enforma.exe --prueba-humo`): sobre el .exe ya empaquetado y en una carpeta temporal con datos inventados, prueba migraciones, argon2, cliente + membresía + abono, ingreso en Recepción, recibo PDF, reportes Excel y PDF, copia cifrada y verificada, los 11 temas de ayuda, la ventana principal de Qt y DPAPI.
- **GitHub Actions** (`.github/workflows/windows.yml`, `windows-latest`): job de **pruebas** (toda la suite en Windows, incluidas las de DPAPI real) y job de **instalador**: manual en PDF → PyInstaller → prueba de humo del .exe → Inno Setup → instala en silencio → revisa archivos y accesos directos → `--solo-migrar`, `--diagnostico` (exige "Protección DPAPI: funciona") y prueba de humo del programa instalado → instancia única con la interfaz abierta → desinstala y comprueba que los datos siguen. Sube el instalador como artifact (90 días) y, con una etiqueta `vX.Y.Z`, lo publica como Release.
- **`construir.bat`**: lo mismo en el PC del dueño con doble clic (crea `.venv`, instala, manual, PyInstaller, prueba de humo, Inno Setup si está instalado).
- **Manual de instalación y respaldo** (`docs/MANUAL_INSTALACION.md`, va en PDF dentro del instalador con `empaquetado/manual_pdf.py`): requisitos, instalar (aviso de SmartScreen), primer arranque, copias de seguridad, diagnóstico y **pasos para verificar DPAPI en el PC del gimnasio**, verificar y restaurar, cambio de computador, actualizar, desinstalar, dónde están los datos, problemas frecuentes, prueba en Windows Sandbox y puesta en marcha en paralelo.
- Ayuda: el tema Copias de seguridad menciona el Diagnóstico.
- `tests/test_dpapi_windows.py` (6 pruebas, solo Windows): proteger/recuperar, archivo sin la clave en claro, archivo alterado, entropía propia de Enforma, diagnóstico y servicio de copias con DPAPI. `tests/test_instalacion.py` (24 pruebas): rutas en desarrollo y empaquetado, versión, contenido del spec, del .iss y del workflow, registro de errores sin variables locales, instancia única (dos copias, carpetas distintas, candado abandonado), traer al frente, versión visible, logo por defecto, diagnóstico (instalación nueva, base, última copia buena y dañada, clave ilegible, archivos faltantes), `main --diagnostico` y `--solo-migrar`, y el manual en PDF. **448 pruebas pasan en Linux** (+6 de DPAPI que solo corren en Windows).

### Verificado en Linux (el .exe de Windows lo construye el workflow)
- El mismo spec empaquetado para Linux: `--solo-migrar`, `--diagnostico` y `--prueba-humo` pasan **sin Python del sistema y con `LANG=C`** (así apareció el problema de `alembic.ini`); con la interfaz abierta, una segunda copia se cierra en 0,9 s y la primera queda registrada como "ya estaba abierto".

### Primera corrida en Windows (GitHub Actions)
- **Instalador:** todo en verde: PyInstaller, prueba de humo del .exe, Inno Setup, instalación silenciosa, diagnóstico con **"Protección DPAPI: funciona"**, prueba de humo del programa instalado, instancia única con la interfaz abierta y desinstalación conservando los datos.
- **Pruebas:** 451 de 455 pasaron; las 6 de DPAPI real pasaron. Las 4 que fallaron eran **errores reales de la Fase 9 que solo aparecen en Windows**, ya corregidos:
  - **Restaurar una copia fallaba en Windows:** la URL de la base trae `C%3A/...` y Alembic la guarda en configparser, que trata el `%` como interpolación. Ahora se escapa (`db/migraciones.py`) y hay una prueba con una URL de Windows.
  - `verificar_backup.py` dejaba abierta la base temporal (`with sqlite3.connect()` no cierra la conexión) y Windows no dejaba borrarla. Ahora usa `closing()`, igual que el diagnóstico.

### Criterios de aceptación (sección 12)
| # | Criterio | Estado | Cómo se comprueba |
|---|---|---|---|
| 1 | Búsquedas < 200 ms con 12.000 clientes | ✅ | `test_rendimiento_clientes.py` en cada ejecución (peor caso medido 52 ms) y `scripts/medir_busqueda.py` |
| 2 | Casillero duplicado falla incluso en la base | ✅ | Índices únicos parciales; `test_casilleros.py` (ORM y SQL directo) y `test_servicio_casilleros.py` |
| 3 | Tarjeta roja con sonido, amarilla ≤ 5 días con fecha, verde | ✅ | `test_asistencia.py` (verde, amarillo, rojo) y `test_ui_recepcion.py`; el sonido va en el .exe y la prueba de humo revisa que exista |
| 4 | Recepción no anula pagos ni inactiva clientes; el admin sí, auditado | ✅ | `test_pagos.py::test_anular_pago_solo_admin_con_motivo`, `test_clientes.py`, `test_permisos.py` |
| 5 | Pago anulado no suma en caja pero se ve con motivo | ✅ | `test_pagos.py::test_cierre_de_caja` |
| 6 | Reporte de asistencia con el casillero de ese día aunque se libere | ✅ | `test_asistencia.py::test_instantanea_del_casillero_no_cambia_al_liberar` |
| 7 | Invitado con el mismo documento no se duplica y su contador sube | ✅ | `test_invitados.py::test_mismo_documento_no_duplica_y_el_contador_aumenta` |
| 8 | Backup se crea, cifra, restaura en temporal y pasa `integrity_check` | ✅ | `test_backups.py::test_ida_y_vuelta_crear_cifrar_restaurar_comparar`; también la prueba de humo y el diagnóstico sobre el .exe |
| 9 | Todas las pantallas con Ayuda y F1 correcta | ✅ | `test_ui_ayuda.py` (F1 en cada módulo, en diálogos modales y en Usuarios) |
| 10 | El instalador funciona en un Windows limpio sin Python | ⏳ | El workflow instala y prueba el .exe en `windows-latest` (el .exe lleva su propio Python, no usa el del runner). La confirmación final en un Windows **realmente** limpio (Windows Sandbox o el PC del gimnasio) la hace el dueño con la sección 12 del manual |

### Decisiones
- **Datos por cuenta de Windows** (`%APPDATA%\Enforma`, recomendado en el plan, sin objeción del dueño): el PC del gimnasio debe usar siempre la misma cuenta. Así lo dice el manual.
- **Instalador sin firma digital** (recomendado en el plan, sin objeción): Windows muestra "editor desconocido"; el manual explica "Más información → Ejecutar de todas formas".
- **Instalación para todos los usuarios en Program Files** (pide administrador una vez); el programa corre como usuario normal.
- **Modo carpeta** en lugar de un solo .exe; **sin UPX**.
- **Diagnóstico en el propio .exe** en lugar de un `verificar_dpapi.py` suelto: el PC del gimnasio no tiene Python. `scripts/diagnostico.py` hace lo mismo en desarrollo.
- El logo del gimnasio queda como logo por defecto de los recibos.

### Pendientes
- **En el PC del gimnasio:** instalar, abrir el Diagnóstico y seguir "Verificar la protección de la contraseña (DPAPI)" del manual; probar en Windows Sandbox si es Windows Pro (criterio 10).
- Fase 10 (importador) cuando el dueño tenga las exportaciones; carnet con QR cuando lo pida; Fase 12 (huella) opcional.

## Fase 9 — Copias de seguridad y restauración ✅ (26/11/2026)

### Qué se hizo
- **Núcleo** (`src/gimnasio/backup/`):
  - `paquete.py`: instantánea con la API de backup de SQLite (sirve con la base en uso, incluye lo que está en el WAL), `PRAGMA integrity_check` sobre la copia, zip con la base, las fotos de los clientes, el logo y un `manifiesto.json` (versión del esquema y conteos). Recibos y reportes no van: se regeneran.
  - `cifrado.py`: formato `.enfbak` = encabezado JSON sin cifrar (fecha, tipo, revisión, parámetros de scrypt, sal y nonce; nunca datos de clientes) + zip cifrado con **AES-256-GCM**, clave derivada con **scrypt** (n=2^15, r=8, p=1). El encabezado va como datos asociados de GCM: cualquier cambio en el encabezado o en el contenido hace fallar el descifrado.
  - `rotacion.py`: 7 diarias, 4 semanales y 12 mensuales (la más reciente de cada grupo, en días de Bogotá; se cuentan días *con copia*).
  - `protector.py`: guarda la contraseña de backups protegida con **DPAPI de Windows** (ctypes, sin dependencias) en `<datos>/clave_backups.bin`, que no entra en las copias. Fuera de Windows (desarrollo/pruebas) se guarda sin protección y la pantalla lo dice.
- **`servicios/backups.py`** (`ServicioBackups`): crear copia (preparar → ejecutar → registrar, para correr la parte pesada en otro hilo sin compartir conexiones), escritura a temporal + relectura con SHA-256 + `os.replace`, copia en el PC (`<datos>/backups`) y en el disco externo/USB si está configurado y conectado (si no, queda en el PC y avisa), rotación por destino, "Copiar a otro disco" (3.ª copia, recordatorio semanal), verificar, restaurar, estado para los avisos y `toca_copia_diaria`. Todo queda en `backups_log` (una fila por destino) y en la auditoría (`backup_creado`, `backup_fallido`, `backup_restaurado`, `backup_copiado_externo`, `backup_clave_configurada/cambiada`).
- **Restaurar:** descifra y revisa en una carpeta temporal (integridad, que tenga usuarios, que la versión del esquema la conozca el programa), relee al usuario (si lo desactivaron no restaura), hace una copia **"antes de restaurar"** del estado actual (se guardan las 5 últimas), cierra el motor, reemplaza base, fotos y logo, borra `-wal`/`-shm`, corre las migraciones (una copia de una versión anterior se actualiza sola), vuelve a poner el historial de copias que no estaba en la copia y registra la restauración. La interfaz vuelve al inicio de sesión.
- **Migración `0007`:** `backups_log.tipo` acepta `seguridad`, CHECK de `resultado` (`exitoso`/`fallido`) e índice por fecha. Probada ida y vuelta (upgrade/downgrade).
- **Parámetros:** `backup_hora` (21 = 9:00 p. m., en Configuración → Parámetros → Copias de seguridad) y `backup_destino` (oculto en Parámetros; se elige desde la pantalla de copias). Nuevo campo `oculto` en `Parametro`.
- **Interfaz:**
  - Módulo **Copias de seguridad** (solo admin, `ui/backups.py`): estado (última copia buena, hora diaria, disco externo conectado o no, contraseña, última copia fuera del local), Backup ahora, Elegir/Quitar disco externo, Copiar a otro disco, Crear/Cambiar contraseña (con advertencia y casilla "la guardé en un lugar seguro"), lista de copias (PC, disco externo y "antes de restaurar") con Verificar, Restaurar y Restaurar desde un archivo, e Historial de intentos.
  - **Barra amarilla** bajo la barra superior: copia buena de más de 2 días o ninguna (todos; Recepción con "Avise al administrador"), falta contraseña, disco desconectado y recordatorio semanal (solo admin). No toma el foco: el campo de código de Recepción sigue listo. Se oculta en pantalla completa.
  - **Copia diaria** en segundo plano (`QThread`) revisada cada minuto en `Aplicacion`, también con la pantalla de inicio de sesión abierta; si falla, reintenta cada hora. **Copia al cerrar** en `app.py` con ventana de espera, sin importar quién cierre.
- `scripts/verificar_backup.py`: restaura la última copia (del PC y del disco externo configurado, o `--archivo`/`--carpeta`) en una carpeta temporal y comprueba integridad, esquema y datos; código de salida 0/1. `scripts/medir_backup.py`: mide crear, verificar y restaurar con la base de prueba.
- Ayuda: tema **Copias de seguridad** reescrito (contraseña, cuándo se hacen, 3-2-1, rotación, avisos, verificar, restaurar, cambio de PC, preguntas frecuentes); parámetro nuevo en Configuración y módulo nuevo en Primeros pasos.
- 38 pruebas nuevas (424 en total): ida y vuelta (crear, cifrar, restaurar, comparar; criterio 8 de la sección 12), clave incorrecta, archivo y encabezado alterados, PC + USB, USB desconectado, sin contraseña, permisos de Recepción, alerta de 2 días, copia diaria y reintento, rotación (unidad y con archivos), tercera copia y recordatorio, restaurar (estado, fotos, copia previa, historial, auditoría), clave incorrecta sin tocar nada, copia de versión nueva rechazada, copia de versión vieja actualizada, usuario desactivado, CHECKs de la tabla, el script de verificación y las pantallas.

### Resultados medidos (base de prueba de 59 MB: 12.000 clientes, 100.000 pagos, 231.000 asistencias)
| Operación | Tiempo |
|---|---:|
| Crear copia (instantánea + integridad + zip + cifrado + escritura verificada) | 3,3 s |
| Archivo resultante | 15,4 MB |
| Verificar copia | 1,2 s |
| Restaurar (incluye la copia previa) | 4,7 s |

### Decisiones
- **Contraseña guardada con DPAPI** (confirmado por el dueño): las copias automáticas no la piden; para restaurar siempre se escribe. Cambiarla no recifra las copias viejas (siguen con la anterior). En otro PC hay que crearla de nuevo.
- **Hora diaria 9:00 p. m.** por defecto (confirmado). Si el programa está cerrado a esa hora, cuenta la copia al cerrar.
- **Copia al cerrar sin importar quién cierre** (confirmado), también desde la pantalla de inicio de sesión. Sin contraseña queda registrada como fallida.
- **Aviso de más de 2 días para todos** (confirmado): Recepción ve "Avise al administrador"; los demás avisos solo el admin.
- Las copias "antes de restaurar" no cuentan para la alerta ni para la rotación 7/4/12; se guardan las 5 últimas en `backups/antes_de_restaurar/`.
- La copia del disco que se lleva fuera del local no se rota (el programa no la controla).
- Las copias se escriben enteras en memoria (archivo de ~15 MB con 12.000 clientes); si la base crece mucho se puede pasar a cifrado por bloques.
- Capturas en `/mnt/project-files/fase9/`.

### Pendientes / para fases siguientes
- Fase 11: probar DPAPI en el PC del gimnasio (la protección real solo existe en Windows; aquí se probó con un protector falso) e incluir el manual breve de respaldo.
- Lista del dueño (PLAN, sección 4): hacer una copia, restaurarla en otra carpeta con `verificar_backup.py`, guardar la contraseña en lugar seguro y llevar una copia semanal fuera del local.

## Fase 8 — Ayuda integrada ✅ (26/11/2026)

### Qué se hizo
- **Contenido** (`src/gimnasio/ayuda/*.md`): 11 temas redactados desde cero en lenguaje sencillo, según cómo quedó cada módulo: Primeros pasos y atajos, Recepción, Clientes, Asistencia, Casilleros, Invitados, Pagos (membresías, abonos, recibos y caja), Reportes, Configuración (parámetros, planes y auditoría), Usuarios y Copias de seguridad. Cada tema explica para qué sirve, los pasos de cada tarea, qué significan colores y avisos, qué puede hacer Recepción y qué solo el administrador, atajos y preguntas frecuentes. Los temas se enlazan entre sí con `[Texto](tema:clave)`.
- **`servicios/ayuda.py`**: catálogo de temas con el permiso que los muestra (el mismo del módulo), lectura de los Markdown (se pueden corregir sin tocar la lógica), buscador sin tildes ni mayúsculas que exige todas las palabras y ordena por relevancia (el título pesa más), fragmento de contexto y tema para F1 (si el usuario no puede ver el del módulo, abre Primeros pasos).
- **`ui/ayuda.py`**: `VisorAyuda` (temas a la izquierda, texto a la derecha, buscador que filtra la lista con el número de coincidencias y resalta las palabras en el texto, enlaces entre temas), `PantallaAyuda` (menú → Ayuda, ya no dice "próximamente") y `DialogoAyuda` (ventana aparte, no modal, que abre F1).
- **F1 contextual**: un filtro de teclado en la aplicación abre la ayuda del módulo activo, también dentro de diálogos modales (fichas, renovaciones, casilleros, usuarios…), donde se abre encima del diálogo para poder usarla. El tema se elige por el archivo de la pantalla (`TEMA_POR_ARCHIVO`) o por `TEMA_AYUDA` / `tema_ayuda()`; en Configuración, la pestaña Usuarios abre el tema Usuarios. F1 reutiliza la misma ventana. Al cerrarla en Recepción, el campo de código vuelve a quedar enfocado.
- `pyproject.toml` empaqueta `ayuda/*.md`.
- 28 pruebas nuevas (386 en total): cada tema tiene archivo y contenido, cada módulo del menú tiene tema, permisos por rol, enlaces válidos, búsqueda, F1 en cada módulo para admin y recepción (criterio 9 de la sección 12), F1 dentro de un diálogo modal, pestaña Usuarios, resaltado sin tildes y la ventana no modal.

### Decisiones
- **Sin textos del software actual** (confirmado por el dueño): la ayuda se escribió desde cero.
- **Carnet con QR y soporte QR en Recepción: quedan para después** (respuesta del dueño). Los clientes se identifican dando su código personal. El `qr_token` sigue existiendo en la base y Recepción ya lo acepta, por si se retoma.
- Recepción ve los temas de sus módulos; Configuración, Usuarios y Copias de seguridad solo el administrador.
- Usuarios tiene tema propio (RF-H1 lo nombra aparte) aunque vive dentro de Configuración.
- F1 abre una ventana aparte en lugar de cambiar de módulo, para no perder lo que se estaba haciendo (sobre todo en Recepción).
- Capturas en `/mnt/project-files/fase8/`.

### Pendientes / para fases siguientes
- Fase 9: completar el tema "Copias de seguridad" (hoy describe cómo funcionará).
- Fase 11: incluir `ayuda/*.md` en el ejecutable de PyInstaller (`ServicioAyuda` acepta otra carpeta).
- Carnet con foto y código (y QR) cuando el dueño lo pida.
- Al cambiar una pantalla en fases futuras, actualizar su archivo de ayuda.

## Fase 7 — Reportes ✅ (26/11/2026)

### Qué se hizo
- **`servicios/reportes.py`**: catálogo único de 27 reportes en 5 grupos. Cada reporte declara si Recepción puede abrirlo; el servicio lo valida (y los servicios de cada módulo mantienen sus límites de "solo hoy").
  - **Clientes:** por vencer en los próximos N días (con teléfono, saldo y casillero), vencidos (con días de vencido; N = últimos N días, 0 = todos), morosos (cada membresía con saldo, con totales), resumen mensual de nuevos, renovaciones y bajas, y el detalle de nuevos, renovaciones y bajas.
  - **Ingresos:** detalle de pagos, por día, por método, por usuario y por plan (con filtros de método, usuario, concepto y plan), pagos anulados (quién y por qué) y cierre de caja. Los anulados no suman y se indican en el encabezado.
  - **Asistencia, casilleros e invitados:** reutilizan los reportes de las Fases 4, 5 y 6 (del día, rango, cliente, franja, ranking, ausentes; lista, vencidos, sugeridos para liberar, por día; visitas, por invitado, por anfitrión).
  - Exportar a Excel y PDF queda en la auditoría (`reporte_exportado`, con reporte, formato y filas).
- **Exportación** (`reportes/exportar.py`): título, filtros y fecha de generación arriba (Excel también), fila de totales en negrita, columnas de dinero como `$ 1.234.567` (en Excel siguen siendo números), números con separador de miles. Los nombres de hoja con caracteres no permitidos se limpian.
- **Pantalla Reportes** (`ui/reportes.py`): lista por grupos a la izquierda, filtros que cambian según el reporte, periodos rápidos (este mes, mes anterior, últimos 30 días, últimos 12 meses, este año, hoy), Enter genera, vista previa con totales abajo, Excel, PDF e Imprimir (Ctrl+P, abre el PDF). La vista previa muestra hasta 2.000 filas; Excel y PDF llevan todas.
- `scripts/seed_datos.py` registra en la auditoría la inactivación de los clientes inactivos (el reporte de bajas la lee de ahí).
- `scripts/medir_reportes.py`: mide cada reporte con un mes y con un año.
- 34 pruebas nuevas (358 en total): permisos de Recepción en el servicio, límites de "solo hoy", cada reporte con datos conocidos, filtros, anulados, exportación con totales y formato de pesos, y la pantalla.

### Resultados medidos (base de prueba: 12.000 clientes, 95.000 membresías, 100.000 pagos)
| Reporte | Un mes | Un año |
|---|---:|---:|
| Clientes por vencer / vencidos / morosos | 84 / 99 / 146 ms | — |
| Nuevos, renovaciones y bajas por mes | 53 ms | 227 ms |
| Ingresos por día, método o usuario | 18 ms | ~210 ms |
| Ingresos por plan | 29 ms | 362 ms |
| Detalle de pagos (7.116 / 86.904 filas) | 177 ms | 1,8 s |
| Renovaciones detalle (6.495 / 79.186 filas) | 209 ms | 1,1 s |
| Cierre de caja | 8 ms | — |

Los reportes de un mes están en la meta de 200 ms o muy cerca. Los de un año con resumen tardan 0,2 a 0,4 s, y los de detalle con decenas de miles de filas 1 a 2 s (traer tantas filas toma ese tiempo). Los resúmenes de ingresos suman en la base y solo unen las tablas que necesitan (bajaron de ~1,1 s a ~0,2 s por año). La asistencia por rango de un año (230.000 filas, Fase 4) tarda varios segundos; la vista previa se limita para que la pantalla no se trabe.

### Decisiones
- **Bajas** (confirmado por el dueño): se cuentan por separado los clientes **inactivados** por el administrador (fecha y motivo desde la auditoría) y los clientes **activos que se vencieron y no renovaron** (mes en que terminó su última membresía). Si un cliente renueva, deja de contar como baja.
- **Renovación:** una membresía no anulada que no es la primera del cliente, contada en la fecha en que se vendió. **Nuevo:** cliente registrado en el periodo.
- **Recepción** (confirmado por el dueño) ve: asistencia de hoy, casilleros (todas las listas), visitas de invitados de hoy, su propio cierre de caja de hoy y **clientes por vencer con teléfono**. Ingresos, morosos, vencidos, movimientos de clientes y los demás, solo el administrador.
- Por vencer y vencidos solo incluyen clientes activos; morosos incluye inactivos (con la columna Estado).
- "Imprimir" genera el PDF y lo abre con el programa predeterminado de Windows, igual que en las fases anteriores.
- Sin cambios de tablas: no hay migración nueva.
- Capturas en `/mnt/project-files/fase7/`.

### Pendientes / para fases siguientes
- Fase 8 (Ayuda): texto de ayuda del módulo Reportes.
- Si se necesitan reportes anuales de detalle más rápidos, agregar un índice que cubra los pagos (requiere migración).

## Fase 6 — Invitados ✅ (26/11/2026)

### Qué se hizo
- **Migración `0006`**: `invitados.busqueda` (nombre sin tildes, se llena al guardar y para los existentes), `invitado_asistencias.eliminada_por`, `eliminada_en` y `autorizada_por` (FK a usuarios) e índice por cliente anfitrión.
- **`servicios/invitados.py`** (permisos y auditoría en el servicio):
  - Registrar invitado (nombre, documento, teléfono). El documento se normaliza (sin puntos, espacios ni guiones) y es único: si ya existe **se reutiliza el mismo registro** (completa el teléfono si faltaba). Avisa si el documento es de un cliente.
  - Corregir nombre y teléfono (Recepción); cambiar el documento solo el administrador.
  - Registrar visita (fecha/hora, usuario y, opcional, el cliente anfitrión). Si ya vino hoy se usa el mismo parámetro de Recepción (`asistencia_duplicada`: avisar y confirmar por defecto).
  - **Contador de visitas** (pedido del dueño, RN-10): nunca se guarda, se cuenta desde `invitado_asistencias` sin las eliminadas. La ficha trae total, visitas del mes, primera y última visita y el detalle de cada fecha (hora, anfitrión, quién la registró y quién autorizó).
  - Eliminar visita con motivo (lógica). Recepción solo las de hoy; el admin cualquiera y es el único que ve las eliminadas.
  - Búsqueda por nombre (sin tildes), documento o teléfono; lista con total, visitas del mes y última visita.
  - Reportes (RF-I5): visitas por rango (opcional: solo las de un cliente anfitrión), visitas por invitado (en el periodo y en total) e invitados por cliente anfitrión. Excel, PDF e impresión (auditados). Recepción solo ve las visitas de hoy.
- **Pantalla Invitados** (`ui/invitados.py`), solo con teclado: documento + Enter (si existe muestra "lleva N visitas", si es nuevo pide el nombre) → teléfono → anfitrión (código o nombre + Enter) → registra. Lista con búsqueda instantánea; doble clic abre la **ficha con el contador grande y la tabla de fechas**. Pestaña Reportes.
- Parámetro nuevo (grupo Invitados): **máximo de visitas de un invitado al mes**, 0 = sin límite (valor por defecto). Al llegar al máximo se avisa y la visita necesita usuario y contraseña de un administrador (si el admin tiene la sesión abierta, autoriza directamente); queda en la auditoría.
- `scripts/medir_invitados.py` y el seed llena `invitados.busqueda`.
- 31 pruebas nuevas (324 en total): reutilización por documento y contador que aumenta (criterio 7 de la sección 12), detalle de fechas, duplicado, límite y autorización, eliminación, permisos, reportes, exportación y pantallas.

### Resultados medidos (base de prueba con 12.000 clientes, 800 invitados y 1.830 visitas)
| Operación | Peor tiempo |
|---|---:|
| Documento + Enter (ficha con contador) | 4 ms |
| Registrar visita | 4 ms |
| Lista de invitados / búsqueda | 6 ms |
| Reporte de visitas (90 días) | 19 ms |
| Reportes por invitado y por anfitrión (90 días) | 7 ms |

### Decisiones
- **Los invitados no pagan** y **no hay límite de invitados por cliente** (respuesta del dueño, sección 13 punto 4 y RF-I6).
- El límite por persona quedó como parámetro apagado (0); quien autoriza al pasarlo es un administrador.
- El anfitrión es opcional. Un invitado no puede ser su propio anfitrión (mismo documento).
- Las visitas de invitados no cuentan en la asistencia de clientes ni en sus reportes.
- Capturas en `/mnt/project-files/fase6/`.

### Pendientes / para fases siguientes
- Fase 7 (Reportes): sumar los reportes de invitados al módulo general de reportes.
- Fase 8 (Ayuda): texto de ayuda del módulo Invitados.
- Si el dueño quiere más adelante cobrar a los invitados, se necesita permitir pagos sin cliente (hoy `pagos.cliente_id` es obligatorio).

## Fase 5 — Casilleros ✅ (26/11/2026)

### Qué se hizo
- **Migración `0005`**: `casillero_asignaciones.fecha_vencimiento` (último día pagado, inclusive), `pagos.casillero_asignacion_id` (FK, con CHECK: solo pagos de concepto "casillero") e índice por fecha de liberación para la lista "por día".
- **`servicios/casilleros.py`** (con permisos y auditoría en cada acción):
  - Catálogo solo admin: crear, crear varios (rango con dígitos y prefijo, omite los existentes), editar número/zona/notas, mantenimiento con nota y habilitar. Un casillero ocupado no pasa a mantenimiento ni a una zona que no corresponda al sexo de quien lo ocupa.
  - Asignar con **vencimiento propio**: desde, días (por defecto 30) y pago opcional en la misma transacción (recibo de concepto "Casillero 015"). Si el pago falla no queda la asignación.
  - Renovar: si sigue al día, el periodo nuevo empieza el día siguiente al vencimiento; si ya venció, empieza hoy. No permite acortar.
  - Cambiar de casillero conservando lo pagado (la asignación anterior queda en el historial con "Cambio al casillero X").
  - Liberar con motivo (vencido, ya no lo quiere, cliente inactivo u otro con detalle). No se borra nada.
  - Corregir vencimiento (solo admin, con motivo), por ejemplo tras anular un pago de casillero.
  - Consultas: de quién es un casillero (historial), qué casillero tiene un cliente, libres por zona compatible.
  - Listas (RF-L5): por estado, zona, sexo del ocupante, casilleros vencidos (con días), por vencer, clientes con membresía vencida o sin membresía, **sugeridos para liberar**, y asignados/liberados por día. Exportación a Excel y PDF (auditada) e impresión.
- **Zonas por sexo** (decisión del dueño): hombres solo M, mujeres solo F, mixto para todos (sexo "Otro" solo mixto). Se bloquea en el servicio.
- **Sugerencia de liberar** (RF-L7): cliente inactivo o casillero vencido hace más de N días (parámetro `casillero_dias_liberar`, 15 por defecto). Se muestra en la lista, la ficha y Recepción; nunca se libera solo. Al inactivar un cliente sigue la pregunta de la Fase 2 (liberar o conservar).
- **Recepción**: la tarjeta muestra "Casillero 015 pagado hasta…", "vence en N días" o "vencido hace N días · sugerido liberar". Si la membresía está vigente pero el casillero vencido, la tarjeta pasa a amarillo ("BIENVENIDO · CASILLERO VENCIDO") y deja entrar. La instantánea del casillero en cada asistencia (RN-11) sigue igual.
- **Pantalla Casilleros** (`ui/casilleros.py`): totales (disponibles, ocupados, mantenimiento, vencidos, sugeridos), filtros, búsqueda por número o cliente, Asignar (busca el cliente), Renovar, Cambiar, Liberar, Historial, Ficha; para el admin además Nuevo, Crear varios, Editar, Mantenimiento y Corregir vencimiento. Doble clic asigna o renueva. Pestaña "Asignados y liberados por día".
- **Ficha del cliente**: pestaña Casillero con Asignar (solo ofrece casilleros de su zona), Renovar, Cambiar, Liberar y el historial con "pagado hasta" y quién liberó.
- Parámetros nuevos (grupo Casilleros): días que cubre el pago (30), precio sugerido (0 = sin precio) y días para sugerir liberar (15).
- `scripts/seed_datos.py`: asignaciones con vencimiento (algunas vencidas) y zonas coherentes con el sexo.
- 36 pruebas nuevas (293 en total): reglas puras, catálogo, permisos, zonas, un cliente ↔ un casillero desde el servicio, pago todo-o-nada, renovar, cambiar, liberar, listas, sugerencias, exportación, Recepción y pantallas.

### Resultados medidos (base de prueba con 12.000 clientes y 240 casilleros)
| Operación | Peor tiempo |
|---|---:|
| Lista completa de casilleros | 49 ms |
| Vencidos / membresía vencida / búsqueda | ~10 ms |
| Resumen (totales) | 10 ms |
| Tarjeta de Recepción con casillero | 9 ms |

### Decisiones
- **Sección 13, punto 1:** "por día" = asignados o liberados en una fecha; "vencidos" = casilleros con su propio vencimiento pasado (y aparte, la lista de clientes con membresía vencida). **El casillero tiene vencimiento propio**, independiente de la membresía (confirmado por el dueño).
- **Sección 13, punto 2:** zonas hombres / mujeres / mixto según el sexo del cliente (confirmado por el dueño).
- "Eliminar" un casillero de un cliente = **liberar** (queda historial con fecha, usuario y motivo). Los casilleros del catálogo no se borran: se ponen en mantenimiento.
- El cobro del casillero se hace al asignarlo o renovarlo, para que el pago corra la fecha. El diálogo "Registrar pago" de la ficha ahora solo ofrece "Otro".
- Anular un pago de casillero no cambia la fecha automáticamente: el admin usa "Corregir vencimiento" con motivo.
- Las asignaciones anteriores a la Fase 5 quedan "sin fecha" hasta que se renueven (no hay datos reales todavía).
- Para "por vencer" del casillero se usa el mismo umbral de días que las membresías.

### Pendientes / para fases siguientes
- Reportes generales de casilleros dentro del módulo Reportes (Fase 7) reutilizando `ServicioCasilleros.listado`.
- Contenido de ayuda del módulo Casilleros (Fase 8).

## Fase 4 — Recepción y asistencia ✅ (26/11/2026)

### Qué se hizo
- **`servicios/asistencia.py`** (Recepción y Asistencia, con permisos y auditoría):
  - Código de 6 dígitos (también sin ceros a la izquierda) o `qr_token`.
  - Tarjeta: foto, nombre, código, plan, vencimiento, días restantes, casillero, alertas activas (críticas primero), cumpleaños y saldo pendiente. **Verde** vigente; **amarillo** por vencer (umbral configurable, "Tu plan vence el dd/mm/aaaa (faltan X días)") o con saldo pendiente; **rojo** vencido, sin membresía, membresía que aún no inicia o cliente inactivo.
  - Cada intento queda guardado con su resultado (RF-R5) y la instantánea del casillero (RN-11).
  - Asistencia duplicada según el parámetro `asistencia_duplicada` (por defecto avisar y confirmar).
  - **Ingreso autorizado**: usuario y contraseña de un administrador activo (`ServicioSesion.verificar_administrador`); los fallos cuentan para el bloqueo igual que el login. El intento rechazado pasa a "autorizado" y la auditoría queda a nombre del administrador, con quién lo registró y el motivo.
  - **Renovar ahora**: abre la renovación de la Fase 3 (`DialogoMembresia`) y, si queda vigente, el intento rechazado pasa a "permitido" o "por vencer" (auditado).
  - Resumen del día: asistentes (clientes distintos), ingresos y rechazados, y los últimos ingresos.
  - Eliminación lógica con motivo: recepción solo las del día; el admin cualquiera. Auditada.
  - Consultas por cliente, día, rango, resultado, sexo y plan (el plan de la membresía que cubría ese día).
  - Reportes: del día, por rango, por cliente, por franja horaria, ranking y "no vienen hace N días" (con teléfono y vigencia). Cada línea de asistencia muestra su casillero. Exportación a Excel y PDF (auditada) e impresión.
- **`servicios/alertas.py`**: crear y resolver alertas manuales (info, advertencia, crítica) con fecha final opcional. No se borran. Nuevo permiso `GESTIONAR_ALERTAS` (admin y recepción).
- **Pantalla Recepción** (`ui/recepcion.py`), solo teclado: campo de código siempre enfocado (los botones no toman el foco), Enter registra, Enter vacío confirma el segundo ingreso, Esc cancela, F2 Renovar ahora, F3 Ingreso autorizado, F4 ficha, F6 búsqueda manual por documento o nombre, F11 pantalla completa (oculta barra y menú), Ctrl + / Ctrl − / Ctrl 0 tamaño de letra (se recuerda en el PC). Tarjeta con ícono y texto además del color. Sonido de alerta (`recursos/alerta.wav` con `winsound` en Windows) en rojo, código no encontrado y duplicado bloqueado. Lista lateral con los últimos ingresos y el contador de hoy.
- **Pantalla Asistencia** (`ui/asistencia.py`): pestaña Registros (filtros, eliminar con motivo, registrar ingreso manual) y pestaña Reportes (vista previa, Excel, PDF, imprimir).
- **Ficha del cliente**: pestaña Alertas con "Nueva alerta…" y "Marcar como resuelta".
- `scripts/medir_asistencia.py`: mide Recepción y reportes sobre una copia de la base del seed.
- Corregido: la prueba del visor de auditoría fallaba según la hora real porque `ServicioUsuarios` no usaba el reloj inyectado; ahora sí.
- 50 pruebas nuevas (257 en total), incluido un lector USB simulado (teclas + Enter) y la ventana principal.

### Resultados medidos (base de prueba con 12.000 clientes y 230.000 asistencias)
| Operación | Filas | Peor tiempo |
|---|---:|---:|
| Ingreso por código (lector) | 1 | 3 ms |
| Resumen del día (lista lateral) | 1 | 8 ms |
| Consulta de hoy | 1.355 | 12 ms |
| Consulta de 30 días (primera página) | 76.770 | 23 ms |
| Reporte del día | 1.355 | 47 ms |
| Reporte por franja (30 días) | 12 | 90 ms |
| Ranking (30 días) | 50 | 92 ms |
| No vienen hace 30 días | 675 | 24 ms |

La consulta de 30 días tardaba ~410 ms ordenando por hora; ordenar primero por día (usa el índice `ix_asistencias_fecha`) la bajó a ~23 ms sin migración.

### Decisiones
- **Asistencia duplicada (sección 13, punto 3):** avisar y pedir confirmación (confirmado por el dueño). Configurable en Parámetros (avisar / bloquear / permitir).
- **Saldo pendiente:** entra con aviso amarillo (aprobado en la Fase 3).
- Los intentos rechazados (vencido o inactivo) se guardan, pero **no cuentan** como asistentes, ni en reportes, ni en el filtro "sin asistir hace N días" de Clientes. El aviso de "ya ingresó hoy" solo mira ingresos efectivos. Al autorizar o renovar, el mismo registro cambia de resultado (no se crea otro).
- "Sin membresía" y "membresía que aún no inicia" se guardan con el resultado `vencido` (la base no tiene otro valor).
- El ingreso autorizado aplica también a clientes inactivos (lo decide el administrador). "Renovar ahora" no aparece para inactivos.
- Recepción consulta la asistencia de hoy o el historial de un cliente, y solo ve el reporte del día (sección 2: reportes básicos). El admin, todo, incluidas las asistencias eliminadas.
- La franja horaria usa la hora de Bogotá (UTC−5 fijo, Colombia no tiene horario de verano).
- No hubo cambios de tablas, así que no hay migración nueva.

### Pendientes / para fases siguientes
- Fase 5: asignar y liberar casilleros desde la ficha y Recepción (la tarjeta ya muestra el casillero y la asistencia guarda la instantánea).
- Fase 7: estos reportes pasan también al módulo Reportes.
- Fase 8: QR del carnet (Recepción ya acepta el `qr_token`).
- Fase 11: empaquetar `recursos/alerta.wav` con PyInstaller.
- Tamaño de letra ajustable: hecho en Recepción; en el resto de pantallas se agrega si se necesita (decirlo en cualquier fase).

## Fase 3 — Planes, membresías y pagos ✅ (26/11/2026)

### Qué se hizo
- **Migración `0004`**: las membresías guardan motivo, usuario y fecha de anulación (con CHECK que exige el motivo) e índice `ix_pagos_membresia_id` para calcular saldos. Las anuladas previas sin motivo reciben uno genérico.
- **`servicios/planes.py`**: crear, editar y activar/desactivar planes (solo admin, auditado). No se borran. Nombre único sin importar tildes ni mayúsculas. Editar precio o duración no toca las membresías ya registradas. Al arrancar, si no hay planes activos para vender, se preparan los planes del gimnasio (ver «Arreglos tras probar el instalador», 27/11/2026).
- **`servicios/pagos.py`**:
  - RN-03: `fecha_fin = inicio + días − 1`. RN-04: si el cliente sigue vigente la renovación inicia el día siguiente a su fin; si venció, hoy o la fecha elegida. Nuevo parámetro `renovacion_anticipada` (día siguiente / hoy).
  - Renovación rápida (`proponer_membresia`): último plan del cliente si sigue activo, fecha de inicio, fin y precio.
  - Registrar membresía con su primer pago (completo o abono) o sin pago. No se permiten membresías que se crucen (con la política "día siguiente"), ni a clientes inactivos, ni con planes desactivados.
  - Precio distinto al del plan: solo admin y con motivo (nuevo permiso `APLICAR_DESCUENTOS`). Recepción puede iniciar una membresía hasta 30 días atrás; más atrás, solo el admin. Máximo 90 días adelante.
  - Pagos: efectivo, tarjeta o transferencia (referencia obligatoria en los dos últimos); conceptos membresía (abono con saldo), casillero u otro (sin membresía). Ningún pago supera el saldo pendiente.
  - Consecutivo de recibo: el mayor entre el parámetro `recibo_siguiente` y el último usado + 1, en la misma transacción del pago; nunca se repite.
  - Anular pago (solo admin, motivo obligatorio). Anular membresía (solo admin) anula también sus pagos con el mismo motivo. Todo queda en la auditoría.
  - Cierre de caja por día de Bogotá: totales por método y por usuario, lista de pagos con los anulados visibles pero sin sumar. Recepción solo ve el suyo de hoy; el admin, cualquier usuario y fecha (permiso `CIERRE_CAJA_GENERAL`).
  - Saldo pendiente por membresía y por cliente (`saldo_cliente`, para el aviso de Recepción en la Fase 4).
- **Recibo PDF** (`reportes/recibo.py`, media carta). Ajuste pedido por el dueño (26/11/2026): el recibo de una membresía muestra "Fecha de pago" y un recuadro destacado **NUEVA VIGENCIA** (del inicio al fin de la membresía pagada). Contenido completo: logo, nombre, NIT, dirección y teléfono del gimnasio; número con prefijo; cliente; concepto con fechas; método y referencia; valor, saldo pendiente justo después de ese pago y quién atendió. Los anulados se reimprimen con marca "ANULADO" y su motivo. Se guardan en `%APPDATA%\Enforma\recibos\` y se abren con el visor de PDF de Windows para imprimir.
- **Interfaz**: Configuración → pestaña **Planes**; en la ficha del cliente, pestaña Membresías (pagado, saldo, observación) con **Renovar membresía (Ctrl+R)**, registrar abono y anular (admin), y pestaña Pagos con registrar pago (casillero u otro), ver/imprimir recibo y anular (admin); aviso de saldo pendiente en la cabecera. Módulo **Pagos** con el cierre de caja del día.
- Corregido: los campos numéricos (Configuración → Parámetros) se veían vacíos porque `setButtonSymbols(NoButtons)` no dibuja el texto con la hoja de estilos; ahora las flechas se ocultan desde el estilo.
- 50 pruebas nuevas (207 en total): fechas RN-03/RN-04 (bisiesto, cambio de año, plan de un día), descuentos y permisos, abonos y saldos, consecutivo, anulaciones, cierre de caja por día y usuario, recibo PDF, migración 0004 y pantallas.

### Resultados medidos (base de prueba con 12.000 clientes)
- Cierre de caja de un día con ~290 pagos: 6,5 ms. Ficha con saldos: 4 ms. Propuesta de renovación: 2 ms.

### Decisiones (aprobadas por el dueño)
- Congelamientos o pausas de membresía: fuera por ahora.
- Abonos permitidos. Un cliente con saldo puede entrar; Recepción mostrará un aviso amarillo (Fase 4).
- Recibo con consecutivo propio y NIT si está configurado; no es factura electrónica.
- El número del recibo se arma con el prefijo **actual**: si se cambia el prefijo, los recibos viejos se reimprimen con el nuevo.

### Pendientes / para fases siguientes
- Fase 4: botón de renovación desde la alerta roja de Recepción (ya existe `DialogoMembresia`) y aviso de saldo pendiente.
- Fase 5: si el casillero tiene cobro propio, usar el concepto "casillero" que ya existe.
- Fase 7: exportar el cierre de caja a Excel/PDF.

## Fase 2 — Clientes ✅ (26/11/2026)

### Qué se hizo
- **Servicio `servicios/clientes.py`** (con permisos por rol y auditoría):
  - Registrar: código de 6 dígitos consecutivo y no editable, `qr_token` aleatorio, documento único, varios teléfonos y correos (el primero es el principal), contactos de emergencia, fecha de autorización de datos.
  - Modificar con auditoría campo por campo (valor anterior → nuevo, solo lo que cambió). Al registrar solo se audita el código, sin copiar datos personales.
  - Activar / inactivar (solo admin, con motivo). Si el cliente tiene casillero, el servicio exige decidir: liberar (queda en el historial con fecha, usuario y motivo, y el casillero vuelve a "disponible") o conservarlo. No existe ningún método para borrar ni para cambiar el código.
  - Foto opcional (PNG/JPG, máx. 5 MB) copiada a `%APPDATA%\Enforma\fotos\<código>.jpg`.
  - Vigencia calculada (vigente, por vencer, vencida, sin membresía) desde la última membresía no anulada y el umbral configurado; nunca se guarda.
  - Búsqueda por código (también sin ceros a la izquierda), documento, teléfono (prefijo), correo, nombre y apellido (sin importar tildes ni mayúsculas). Filtros: estado, vigencia, sexo, plan, rango de fecha de registro, cumpleaños del mes y "sin asistir hace N días". Orden por cualquier columna y paginación en la base.
  - Exportar la lista filtrada a Excel y PDF (`reportes/exportar.py`, genérico para los reportes de la Fase 7).
- **Migración `0003`**: columna `clientes.busqueda` (nombre normalizado). La calcula el modelo al guardar y la migración la llena para los clientes existentes.
- **Interfaz**: pantalla Clientes con buscador instantáneo, dos filas de filtros, tabla con carga virtual (páginas de 200) y orden por columna en la base, menú contextual y exportación; formulario de registro/edición; ficha con pestañas Datos, Contactos, Membresías, Pagos, Asistencias, Casillero y Alertas; Ctrl+K abre la ficha (si hay varios resultados muestra una lista para elegir con Enter). Atajos: Ctrl+N nuevo cliente, Ctrl+F buscar.
- `scripts/medir_busqueda.py`: mide los tiempos de búsqueda sobre una base del seed.
- 157 pruebas pytest (74 nuevas): registro, unicidad, validaciones, permisos por rol, auditoría por campo, inactivación con casillero, vigencia, búsquedas, filtros, orden, exportación, migración, pantallas y rendimiento con 12.000 clientes.

### Resultados medidos (12.000 clientes del seed, conteo + primera página)
| Búsqueda | Resultados | Tiempo |
|---|---:|---:|
| Código exacto | 1 | 3 ms |
| Documento (prefijo) | 7 | 3 ms |
| Teléfono (prefijo) | 81 | 5 ms |
| Apellido «gomez» | 495 | 16 ms |
| Nombre y apellido «maria rodri» | 40 | 22 ms |
| Correo | 8.456 | 16 ms |
| Vigencia "por vencer" | 1.298 | 48 ms |
| Plan | 7.036 | 33 ms |
| Sin asistir hace 30 días | 4.375 | 22 ms |

Peor caso: 52 ms (meta < 200 ms). Exportar los 12.000: Excel ~3 s, PDF ~5 s. La prueba `tests/test_rendimiento_clientes.py` lo verifica en cada ejecución.

### Decisiones
- **Recepción** modifica solo teléfonos, correos, contacto de emergencia y dirección (confirmado). También puede registrar la autorización de datos (no retirarla) y cambiar la foto. El resto solo el admin.
- **Tipos de documento:** CC, TI, CE, PAS (pasaporte) y PPT. CC y TI solo números (5 a 11 dígitos); los demás, de 3 a 20 letras o números. Se guardan sin puntos ni espacios.
- **Teléfonos** se guardan solo con dígitos (y el `+` inicial si lo tienen), entre 7 y 15 dígitos. Correos en minúsculas.
- **Vigencia:** el día de `fecha_fin` quedan 0 días y el cliente sigue "por vencer" (puede ingresar, RN-03).
- **Búsqueda numérica:** con 1 o 2 dígitos solo busca el código exacto; desde 3 dígitos también documento y teléfono por prefijo (evita listar miles de teléfonos).
- **Búsqueda por nombre:** columna normalizada en lugar de calcularla en cada consulta (bajó de ~150 ms a ~20 ms).
- **Exportar la lista de clientes:** solo el admin (contiene datos personales de todos los clientes) y queda en la auditoría con formato y cantidad. Si recepción la necesita, se cambia el permiso.

### Pendientes / para fases siguientes
- Membresías, pagos y alertas se ven en la ficha (solo lectura); se registran en las Fases 3 y 4. La asignación de casilleros va en la Fase 5.
- Carnet con foto y QR (RF-C7): Fase 8.
- Tomar la foto con cámara web: por ahora se elige un archivo.

## Fase 1 — Acceso, roles, auditoría y configuración ✅ (26/11/2026)

### Qué se hizo
- **Servicios** (`servicios/`), únicos que tocan la base:
  - `permisos.py`: la tabla de la sección 2 como lista de permisos por rol; `exigir()` en cada servicio.
  - `sesion.py`: login con argon2 (rehash automático si cambian los parámetros), bloqueo temporal tras N intentos, cierre de sesión, cambio de contraseña propia y `ControlInactividad`.
  - `usuarios.py`: primer administrador, crear, editar, desactivar/activar y restablecer contraseña. Sin método para borrar.
  - `auditoria.py`: registro (con el mismo commit de la acción) y visor con filtros por fechas de Bogotá, usuario, acción y texto.
  - `configuracion.py`: parámetros tipados con validación (por vencer, asistencia duplicada, inactividad, intentos, minutos de bloqueo, datos del gimnasio, prefijo y consecutivo de recibos) y logo para recibos.
  - `contenedor.py`: arma todos los servicios sobre la misma fábrica de sesiones.
- **Migración `0002`**: columna `usuarios.debe_cambiar_clave`.
- **Interfaz** (`ui/`): login (solo teclado: Enter pasa a la contraseña y Enter entra), primer arranque que pide crear el administrador, cambio obligatorio de contraseña temporal, ventana principal con barra lateral, búsqueda global con Ctrl+K (sin datos aún), usuario actual y cierre de sesión; Configuración con pestañas Parámetros, Usuarios y Auditoría. Los módulos de fases futuras muestran "se construye en la Fase N".
- `python -m gimnasio.app` ahora abre la interfaz; `--solo-migrar` solo prepara la base.
- 83 pruebas pytest (54 nuevas): permisos por rol, bloqueo y desbloqueo, inactividad, usuarios que no se borran, último administrador, auditoría sin contraseñas, configuración y pantallas en modo offscreen.

### Decisiones
- **Bloqueo:** 5 intentos y 15 minutos (los dos configurables). Durante el bloqueo ni la clave correcta entra. El mensaje para usuario inexistente o clave mala es el mismo, y se verifica contra un hash de relleno para no delatar qué usuarios existen.
- **Contraseñas:** mínimo 8 caracteres, sin otras reglas. Los usuarios creados por el admin y las claves restablecidas obligan a cambiarla al entrar.
- **Siempre queda un administrador activo:** nadie puede desactivarse a sí mismo ni quitarse el rol de admin, y no se puede desactivar ni degradar al último admin activo.
- **Permisos contra la base:** cada operación de administración relee al usuario; si lo desactivaron o le cambiaron el rol con la sesión abierta, se rechaza de inmediato.
- **Inactividad:** cuenta teclas, clics y rueda del ratón. En Recepción nunca cierra la sesión (RF-A2). El tiempo nuevo aplica desde el siguiente inicio de sesión.
- **Consecutivo de recibos:** solo puede aumentar desde Configuración, para no repetir números.
- **Lectura de configuración:** cualquier usuario con sesión puede leer parámetros (Recepción necesita el umbral de "por vencer"); solo el admin los cambia y queda en auditoría con valor anterior y nuevo.
- El logo se copia a la carpeta de datos (`%APPDATA%\Enforma\logo.png`), PNG o JPG de máximo 2 MB.

### Pendientes / para fases siguientes
- Pregunta abierta 7 (cuántos usuarios de recepción y turnos): se asumió un usuario por persona; se crean desde Configuración → Usuarios.
- Tamaño de letra ajustable (sección 6, accesibilidad): se agrega junto con Recepción en la Fase 4.
- La búsqueda global (Ctrl+K) se conecta a clientes en la Fase 2.

## Fase 0 — Base del proyecto ✅ (26/11/2026)

### Qué se hizo
- Estructura `src/gimnasio/` (db, modelos, servicios, ui, reportes, backup, ayuda, recursos), `scripts/`, `tests/`, `migraciones/`.
- `requirements.in` (dependencias directas) y `requirements.txt` con versiones fijas resueltas para Windows + Python 3.12.
- `config.py`: datos en `%APPDATA%\Enforma` (fuera de la carpeta de instalación); se puede cambiar con `ENFORMA_DATOS` o `ENFORMA_DB_URL`.
- Motor SQLite con `journal_mode=WAL`, `foreign_keys=ON`, `synchronous=NORMAL` y `busy_timeout` en cada conexión.
- Los 16 modelos de la sección 5 con CHECK, claves foráneas, todos los índices obligatorios y los índices únicos parciales `uq_casillero_activo` y `uq_cliente_casillero_activo`.
- Alembic configurado (modo batch para SQLite) y migración inicial `0001_esquema_inicial`.
- `scripts/seed_datos.py`: 12.000 clientes falsos (Faker es_CO) con contactos, planes, membresías, pagos (incluye abonos y anulados), casilleros con historial, asistencias de 90 días (incluye eliminadas con motivo), invitados con visitas y alertas.
- 29 pruebas pytest: reglas de casilleros (ORM y SQL directo), esquema vs modelos, índices, pragmas, restricciones, UTC y coherencia del seed.

### Resultados medidos (base con 12.000 clientes)
- Seed completo: ~10 s (≈ 12.000 clientes, 95.000 membresías, 100.000 pagos, 230.000 asistencias).
- Consultas directas: código, documento y teléfono < 0,1 ms; apellido por prefijo ~1,4 ms; nombre "contiene" ~2,8 ms. La medición formal con la búsqueda real va en la Fase 2.

### Decisiones
- **Código del cliente = identificador único** (confirmado por el dueño): 6 dígitos con ceros a la izquierda, protegido además con un CHECK en la base.
- Restricciones extra en la base (además de la sección 5): referencia obligatoria en tarjeta/transferencia, motivo obligatorio al anular pagos o eliminar asistencias, montos > 0, `fecha_fin >= fecha_inicio`, liberación de casillero no anterior a la asignación.
- Montos en pesos enteros (COP sin decimales). Fechas-hora con el tipo `FechaHoraUTC`: rechaza fechas sin zona horaria y guarda en UTC. `asistencias.fecha` es el día local de Bogotá.
- La vigencia no se guarda en ninguna tabla.
- Se agregaron `ix_alertas_cliente_id_activa`, `ix_invitado_asistencias_fecha` y `ix_casillero_asignaciones_fecha_asignacion` para Recepción y reportes por día.
- Se usa `PySide6-Essentials` en lugar de `PySide6` completo (evita WebEngine, el instalador queda más liviano). Si luego se necesitan gráficas (QtCharts) se agrega `PySide6-Addons`.
- Usuarios del seed: `admin`, `recepcion1`, `recepcion2` con clave de prueba `Enforma2026!` (solo bases de prueba).

### Pendientes / para fases siguientes
- Fase 1: login, roles, auditoría, configuración y ventana principal.
- Fase 11: con PyInstaller, la ruta de `alembic.ini` y `migraciones/` debe empaquetarse junto al ejecutable (`db/migraciones.py` hoy la busca en la raíz del proyecto).
- Preguntas abiertas de la sección 13: se resuelven en sus fases.
