# Pasanaku

Aplicación web para organizar **pasanakus**: grupos de ahorro rotativo en los que varias personas aportan una cantidad fija cada cierto tiempo y, en cada ronda, una de ellas recibe el total reunido.

> **Pasanaku no maneja dinero.** No hay pasarelas de pago ni datos bancarios. La app solo organiza los turnos, registra cada aporte como «pendiente», «pagado» o «retrasado» y muestra el estado del grupo. El dinero se entrega fuera de la app.

## Cómo funciona un pasanaku

1. Una persona crea el grupo y es su **administrador**: fija el nombre, el importe que aporta cada participante, la moneda (EUR por defecto), la frecuencia (semanal, quincenal o mensual), la fecha de la primera ronda y el máximo de participantes.
2. El administrador comparte el **código de invitación**; los demás se unen con él desde «Unirse». Nadie puede unirse dos veces.
3. Antes de empezar se puede definir el **orden de cobro** a mano o dejar que se sortee. Hacen falta al menos 2 participantes.
4. Al **iniciar** el pasanaku se crean tantas rondas como participantes. Cada ronda tiene un beneficiario y un aporte por participante (el beneficiario también aporta).
5. En la ronda en curso se marcan los aportes como pagados (solo el administrador, o cada participante el suyo si el administrador lo permite).
6. Si un aporte llega tarde y el grupo tiene **multa por retraso**, la app la calcula con las reglas del grupo y el administrador la marca como cobrada o la perdona (la multa no bloquea el cierre de la ronda). Cada participante recibe **recordatorios** en el móvil antes de la fecha, el día y mientras se retrase.
7. Cuando **todos** los aportes están pagados, el administrador **cierra la ronda**: el beneficiario queda registrado como cobrador y empieza la siguiente. No se pueden saltar rondas ni cerrar una con aportes pendientes o retrasados.
8. Tras la última ronda el grupo pasa a «finalizado». Una vez iniciado, nadie puede abandonar el grupo; el administrador solo puede cancelarlo antes de iniciarlo.
9. Todo queda en el **registro de actividad** con usuario y fecha, y el **historial** muestra todas las rondas, beneficiarios, aportes y fechas.

## Multas por retraso y recordatorios

**Multas, configurables por grupo.** El administrador las define al crear el grupo (o mientras está sin iniciar); una vez iniciado ya no cambian, para que todos conozcan las reglas:

| Tipo | Cómo se calcula |
|---|---|
| Sin multa | No hay multa (por defecto). |
| Cantidad fija | Una sola vez por pagar tarde. |
| Porcentaje del aporte | Un % del aporte, una sola vez. |
| Cantidad por día | Una cantidad por cada día de retraso. |

Además: **días de gracia** (hasta 30; el retraso cuenta a partir de ahí) y un **máximo** opcional. Ejemplo: aporte de 50 €, multa de 2 € por día, 1 día de gracia y máximo de 10 €; quien paga 4 días tarde debe 6 €. La multa de un aporte se recalcula cada día mientras esté sin pagar, se **congela** cuando se paga y, una vez marcada como cobrada o perdonada, ya no cambia. La app **no mueve el dinero**: el administrador marca la multa como cobrada cuando la ha recibido fuera de la app.

**Recordatorios al móvil (notificaciones push).** Gratis y sin proveedor: se usan las notificaciones del propio navegador (Web Push). Cada persona los activa una vez en **Mi cuenta → Recordatorios en este móvil**; en iPhone hay que añadir antes la app a la pantalla de inicio. Cada grupo decide si avisa y con cuántos días de antelación (0 a 14). Se avisa antes de la fecha, el día de la fecha y cada día de retraso (hasta 7); la multa acumulada sale en el aviso de retraso. Un aviso no se repite en el mismo día, y solo se da por enviado si algún móvil lo aceptó. Al cerrar sesión, ese móvil deja de recibir los avisos de quien se fue.

**Para activarlos en el servidor:**
1. `python manage.py generate_vapid_keys` y copia las tres líneas que imprime en `backend/.env` (la clave privada es secreta).
2. Programa una tarea **diaria** (cron) que primero marca los retrasos y calcula las multas, y después envía los avisos:
   ```
   0 8 * * *  cd /ruta/backend && .venv/bin/python manage.py update_round_statuses && .venv/bin/python manage.py send_reminders
   ```
3. Sin claves, la app funciona igual: solo se desactivan los recordatorios y «Mi cuenta» lo explica.

## Notificaciones, correos y app instalable (Fase 5)

**Notificaciones en la app.** La campana del encabezado muestra cuántas tienes sin leer, abre un panel con las últimas y lleva a `/notifications` (historial completo con paginación, filtro «sin leer» y «Marcar todas como leídas»). Se crean cuando: se inicia un grupo y se asigna turno, se registra el pago de un aporte (avisan a quien cobra la ronda y, si lo registró otra persona, al que pagó), se cierra una ronda (avisa a todos y al siguiente beneficiario) y se acerca o pasa la fecha límite de una ronda (lo hace el comando de recordatorios). Cada persona solo ve y marca las suyas; la de otra persona responde 404. El contador se actualiza cada 60 segundos, solo con la sesión iniciada y la pestaña visible, al volver a la pestaña y tras cualquier cambio que hagas. No hay WebSockets.

*Decisión: servicios explícitos, no señales de Django.* Las notificaciones se crean con funciones de `pasanaku/inbox.py` llamadas desde `services.py` (donde ocurre cada hecho). Una señal `post_save` no sabe quién hizo la acción ni a quién avisar, se dispara también en los cambios masivos de las tareas diarias y esconde el comportamiento lejos de la regla de negocio. Así la lógica existente no cambia: solo se añade una línea al final de cada servicio. Cada aviso lleva una clave anti-duplicados con restricción única en la base de datos, por lo que el mismo hecho nunca aparece dos veces, ni aunque se repita la llamada.

**Correos transaccionales.** En español, en HTML y texto plano, con grupo, importe, fecha límite, beneficiario y un botón que apunta a `FRONTEND_URL`: recordatorio de pago próximo, aporte retrasado (con la multa acumulada), «es tu turno de cobro» y ronda cerrada (esta última se envía al cerrar la ronda, ya confirmada la transacción). Un fallo del servidor de correo nunca rompe la acción del usuario: se registra y el comando lo reintenta en la siguiente ejecución. Cada correo enviado queda en la tabla `EmailLog` (visible, solo lectura, en el panel de administración).

| Variable (`backend/.env`) | Descripción |
|---|---|
| `EMAIL_HOST` | Servidor SMTP. **Vacío = los correos se imprimen en la consola** (desarrollo). Con valor, se envían por SMTP. |
| `EMAIL_PORT`, `EMAIL_USE_TLS` | Puerto (587 por defecto) y TLS (`True`). |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Credenciales SMTP. Solo en el `.env` o en las variables del hosting, nunca en Git. |
| `DEFAULT_FROM_EMAIL` | Remitente, por ejemplo `Pasanaku <no-reply@tudominio.com>`. |
| `FRONTEND_URL` | Dirección de la app (`http://localhost:5173` en local); los botones de los correos apuntan aquí. |

**Probar los correos en local.** Con `EMAIL_HOST` vacío no hace falta ninguna cuenta: inicia un grupo (o usa `seed_demo_data`), ejecuta el comando de abajo y verás los correos completos (cabeceras, texto y HTML) en la terminal del backend. `python manage.py send_pasanaku_reminders --dry-run` solo cuenta lo que se enviaría.

**Recordatorios: `send_pasanaku_reminders`.** Para cada aporte sin pagar de un grupo activo (con los recordatorios activados en el grupo) avisa por correo y en la app, con las mismas fechas que los avisos al móvil: los días de antelación que elija el grupo, el día del vencimiento y cada día de retraso (hasta 7). Además envía un correo «es tu turno» al beneficiario de la ronda en curso (una sola vez por ronda). Es seguro ejecutarlo varias veces: cada mensaje tiene una clave (`<tipo>:<aporte>:<día>`, `turn:<ronda>`) con restricción única, se registra *antes* de enviar y, si el envío falla, se retira para reintentarlo. Nunca cierra rondas ni cambia aportes.

```
# cron, una vez al día
0 8 * * *  cd /ruta/backend && .venv/bin/python manage.py update_round_statuses && .venv/bin/python manage.py send_pasanaku_reminders
```

Sirve igual para un workflow programado de GitHub Actions o el scheduler de Railway/Render: solo hay que ejecutar ese comando con las variables de entorno del backend. Los avisos al móvil (`send_reminders`) siguen siendo independientes.

**App instalable (PWA).** `vite-plugin-pwa` genera con Workbox el manifest (nombre, colores, `standalone`, iconos de 192, 512 y *maskable*) y el service worker (`src/sw.ts`, el mismo que muestra los avisos push). Se registra con `registerType: "prompt"`: cuando hay una versión nueva sale `UpdatePrompt` («Actualizar» / «Más tarde») y nunca se aplica sola; `InstallPrompt` ofrece instalar solo si el navegador lo permite, sin barra emergente del navegador, y tras «Ahora no» no vuelve a preguntar en 30 días.

**Cómo funciona el modo offline.** Se guardan en caché solo los archivos estáticos (JS, CSS, fuentes e iconos) y `offline.html`. **Las peticiones a `/api/` van siempre a la red y nunca se guardan**: no queda ningún dato privado en el dispositivo. Abrir la app sin conexión (o si el servidor tarda más de 4 segundos) muestra la página «No hay conexión» con un botón para reintentar; si la conexión se pierde con la app ya abierta, aparece un aviso amarillo arriba. Por eso no se puede usar la app sin internet: es un modo offline básico a propósito.

**Probar la PWA en Chrome.** Con `npm run build` y `npm run preview` (la PWA se comprueba con la versión compilada; en `npm run dev` el service worker también está activo, pero sin precaché real):
1. Abre la app y las DevTools → *Application* → *Manifest*: nombre, iconos y «Installability» sin errores. En *Service Workers* debe aparecer `sw.js` activo.
2. Instalar: icono de instalar en la barra de direcciones, o el aviso «Instalar» de la app.
3. Offline: DevTools → *Network* → *Offline* y recarga: sale la página «No hay conexión». En *Application* → *Cache Storage* no debe haber nada de `/api/`.
4. Actualización: cambia algo, vuelve a hacer `build`, recarga: aparece «Hay una versión nueva» (con *Update on reload* desactivado).

## Exportar el historial (CSV y PDF)

En la página de un grupo, pestaña **Historial de rondas**, el panel plegable **Exportar historial** descarga el historial del grupo como **CSV** (para abrirlo en Excel o LibreOffice) o como **PDF** (para guardarlo o compartirlo). Se puede filtrar por fechas (de la ronda), estado de la ronda y estado del aporte; sin filtros se exporta todo. Cualquier participante del grupo puede exportar; quien no pertenece al grupo recibe un 404, como con el resto de datos del grupo. No salen correos ni teléfonos, solo lo que el grupo ya muestra a sus miembros.

- **CSV:** separador `;`, UTF-8 con BOM (Excel lee bien los acentos), importes con coma decimal y fechas ISO. Columnas: Ronda, Fecha programada, Fecha de cierre, Beneficiario, Participante, Importe, Estado del aporte, Fecha de pago, Registrado por y, además, Multa por retraso y Estado de la multa. Al final va un resumen: total aportado, total recibido por cada beneficiario, rondas cerradas, aportes pendientes y retrasados, y multas. Se genera por trozos (`StreamingHttpResponse`) y los nombres que empiezan por `= + - @` llevan una comilla delante para que la hoja de cálculo no los ejecute como fórmula.
- **PDF:** hecho con `reportlab` (sin navegador ni otras herramientas): portada con grupo, moneda, frecuencia, periodo y fecha de generación; resumen general; tabla de rondas; detalle de aportes; y pie con «Página X de Y».
- Las exportaciones quedan en el registro de actividad del grupo y tienen un límite de 30 por hora y persona.
- Parámetros opcionales: `from`, `to` (AAAA-MM-DD), `round_status`, `contribution_status`. Si alguno no es válido, la API responde 400 con el campo y el motivo.

## Panel de administración

El panel de Django (`/admin/`, o la dirección de `ADMIN_URL`) es para quien gestiona la plataforma, no para los administradores de cada grupo, que trabajan en la propia app. Está en español, con filtros y buscadores, y permite:

- ver y filtrar **grupos** (con sus participantes), **rondas**, **aportes**, **suscripciones push**, **recordatorios enviados** y el **registro de actividad** (solo lectura: es una prueba y no se puede editar ni añadir);
- acciones sobre los aportes: **marcar como pagados**, **marcar multas como cobradas** y **perdonar multas** (las rondas cerradas y los grupos que no están en marcha no se tocan);
- enviar un **aviso de prueba** a los móviles seleccionados.

Los grupos, rondas y aportes **no se crean a mano** en el panel: los genera la app con sus reglas. Los teléfonos de los perfiles no aparecen en los listados.

Crea la primera cuenta con `python manage.py createsuperuser` (te pide los datos; no hay credenciales en el código). Para desarrollo, `python manage.py seed_demo_data --con-admin` crea además el superusuario `demo_root`. **En producción:** usa HTTPS, una contraseña larga y cambia `ADMIN_URL` por una dirección menos obvia.

## Estructura

```
pasanaku/
├── backend/            Django 5 + Django REST Framework + SimpleJWT
├── frontend/           Vue 3 + Vite + TypeScript + Tailwind 4 + DaisyUI 5 + Pinia
├── design-system/      Decisiones de diseño (paleta, tipografía, reglas)
├── docker-compose.yml  PostgreSQL para desarrollo
└── README.md
```

## Requisitos

- Python 3.12 o superior
- Node.js 22 o superior
- Docker (para PostgreSQL en desarrollo)
- Las dependencias de Python (`pip install -r requirements.txt`) incluyen `reportlab`, que genera los PDF; no hace falta instalar nada más en el sistema.

## Puesta en marcha

### 1. Base de datos

```bash
cp .env.example .env          # elige tu propia contraseña en POSTGRES_PASSWORD
docker compose up -d db
```

PostgreSQL queda en `127.0.0.1:5432` (cambia `POSTGRES_PORT` si ya lo usas).

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # rellena SECRET_KEY y DATABASE_URL (la misma contraseña que en el paso 1)
python manage.py migrate
python manage.py runserver
```

La API queda en <http://localhost:8000/api/v1/>.

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

La app queda en <http://localhost:5173>.

## Variables de entorno

**`.env`** (raíz, para Docker Compose)

| Variable | Descripción |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER` | Nombre de la base de datos y del usuario. |
| `POSTGRES_PASSWORD` | Contraseña de PostgreSQL. Obligatoria, elige la tuya. |
| `POSTGRES_PORT` | Puerto en tu máquina (5432 por defecto). |

**`backend/.env`**

| Variable | Descripción |
|---|---|
| `DEBUG` | `True` solo en desarrollo. |
| `SECRET_KEY` | Clave secreta de Django. Genera una propia: `python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"` |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por comas. |
| `DATABASE_URL` | Conexión a PostgreSQL, por ejemplo `postgres://pasanaku:CLAVE@127.0.0.1:5432/pasanaku`. |
| `CORS_ALLOWED_ORIGINS` | Solo el origen del frontend (`http://localhost:5173`). |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_CLAIM_EMAIL` | Claves de los recordatorios push (`generate_vapid_keys`) y un correo de contacto con `mailto:`. Vacías = recordatorios desactivados. |
| `GOOGLE_CLIENT_ID`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | Acceso con Google y GitHub (ver «Acceso con Google y GitHub»). Vacías = esa forma de entrar queda desactivada. |
| `ADMIN_URL` | Dirección del panel de administración (por defecto `admin/`, con la barra final). |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL`, `FRONTEND_URL` | Correos de recordatorio (ver «Notificaciones, correos y app instalable»). `EMAIL_HOST` vacío = los correos salen por la consola. |

**`frontend/.env`**

| Variable | Descripción |
|---|---|
| `VITE_API_URL` | URL de la API, acabada en `/api/v1`. |
| `VITE_CONTROLLER_NAME`, `VITE_CONTACT_EMAIL` | Quién es el responsable de los datos; se muestran en la política de privacidad. **Rellénalos antes de publicar la app**; mientras estén vacíos, la política avisa de que están pendientes. |

En el frontend, `VITE_GOOGLE_CLIENT_ID` y `VITE_GITHUB_CLIENT_ID` son los mismos identificadores (nunca el secreto). Sin ellos, los botones salen desactivados en desarrollo y no aparecen en producción.

Ninguno de los archivos `.env` se sube a Git.

## Verificación en dos pasos

Cada usuario la activa en «Mi cuenta»: escanea un QR con su app de autenticación, confirma con un código y guarda 10 códigos de recuperación de un solo uso. A partir de ahí se pide el código al entrar con contraseña, con Google o con GitHub. Cinco códigos erróneos la bloquean 15 minutos.

- El secreto se guarda cifrado con una clave derivada de `SECRET_KEY`: **si cambias `SECRET_KEY`, las apps configuradas dejan de valer** (los códigos de recuperación siguen funcionando).
- Si alguien pierde el móvil y los códigos, borra su fila en el panel de administración → «Verificaciones en dos pasos».
- El panel de administración no pide el segundo factor.
- Las cuentas creadas con Google o GitHub tienen que crear una contraseña antes de poder activarla.

## Acceso con Google y GitHub

1. **Google:** en console.cloud.google.com, pantalla de consentimiento y después «Credenciales» → «ID de cliente de OAuth» de tipo web. En «Orígenes de JavaScript autorizados»: `https://pasanaku-web.vercel.app` y, para desarrollo, `http://localhost:5173` y `http://localhost`.
2. **GitHub:** en github.com/settings/developers → «New OAuth App». Callback: `https://pasanaku-web.vercel.app/auth/github/callback`. Para desarrollo hace falta otra app con `http://localhost:5173/auth/github/callback`.
3. Pon las variables en Vercel (API y frontend) y vuelve a desplegar. **Antes** de publicar el código hay que aplicar las migraciones en producción.

Si alguien entra con Google o GitHub y ya había una cuenta con ese correo creada con contraseña, se vinculan, se quita la contraseña y se cierran sus sesiones: el registro no comprueba los correos, así que quien la puso podría ser otra persona. Las cuentas de administración no se vinculan.

## Comandos útiles

```bash
# Backend (desde backend/)
python manage.py createsuperuser        # crea un superusuario (te pide los datos; no hay credenciales en el código)
pytest                                  # 234 pruebas, con SQLite en memoria (no necesita Docker)
pytest --ds=config.settings             # las mismas pruebas contra PostgreSQL
python manage.py update_round_statuses  # marca como «retrasado» los aportes cuya ronda ya pasó y calcula las multas
python manage.py send_reminders         # envía los recordatorios de hoy al móvil (necesita las claves VAPID)
python manage.py send_pasanaku_reminders  # recordatorios por correo y avisos en la app (--dry-run para solo contar)
python manage.py generate_vapid_keys    # genera las claves de los recordatorios para el .env
python manage.py seed_demo_data         # datos de ejemplo (--password o DEMO_PASSWORD; si no, genera una y la muestra una vez; --reset para recrearlos; --con-admin añade el superusuario demo_root del panel)

# Frontend (desde frontend/)
npm test                                # Vitest (63 pruebas, incluida una que compila la app y comprueba manifest y service worker)
npm run build                           # comprobación de tipos y compilación (genera también manifest.webmanifest y sw.js)
npm run preview                         # sirve la versión compilada, para probar la PWA
```

### Datos de ejemplo

`seed_demo_data` crea el administrador `demo_admin` y tres usuarios más (`demo_luis`, `demo_marta`, `demo_pedro`), con:

- un grupo **sin iniciar** con 4 participantes, listo para iniciar;
- un grupo **en marcha** con la ronda 1 cerrada y la ronda 2 en curso, con aportes en los tres estados y una multa fija de 5 € (1 día de gracia) que ya ha multado a los aportes retrasados.

Son cuentas solo para desarrollo local.

### Tareas programadas

`update_round_statuses` (retrasos y multas) y `send_reminders` (avisos al móvil) están pensados para ejecutarse una vez al día con cron (ver arriba). Nunca cierran una ronda: solo el administrador lo hace. No hay Celery ni Redis todavía; la lógica está en `pasanaku/services.py` (`mark_late_contributions`, `assess_late_fees`) y `pasanaku/reminders.py` para poder enchufarla más adelante. Los avisos pasan por `pasanaku/notifications.py`: un canal nuevo (SMS, correo) se añadiría ahí sin tocar la lógica de los recordatorios.

## API

Versionada en `/api/v1/`. Las rutas salvo `auth/register/`, `auth/login/` y `auth/token/refresh/` exigen `Authorization: Bearer <token>`.

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/auth/register/` · `/auth/login/` · `/auth/token/refresh/` | Cuenta (exige `accept_privacy: true`) y sesión (el acceso admite correo o usuario) |
| GET · PATCH · DELETE | `/auth/me/` | Usuario y perfil · editar · borrar la cuenta (pide la contraseña) |
| GET | `/auth/me/export/` | Descarga todos los datos del usuario en JSON |
| GET · POST | `/groups/` | Mis grupos · crear grupo |
| GET · PATCH | `/groups/{id}/` | Detalle · editar (solo el administrador) |
| POST | `/groups/{id}/invite-code/` | Código nuevo (administrador, antes de iniciar) |
| POST | `/groups/join/` | Unirse con `{"code": "..."}` |
| POST | `/groups/{id}/order/` | Definir el orden de cobro (administrador, antes de iniciar) |
| POST | `/groups/{id}/start/` | Iniciar con `{"order_mode": "random" o "manual"}` |
| POST | `/groups/{id}/cancel/` · `/groups/{id}/leave/` | Cancelar (administrador) · salir (antes de iniciar) |
| GET | `/groups/{id}/rounds/` · `/history/` · `/activity/` | Rondas · historial · registro de actividad |
| GET | `/notifications/` · `/notifications/unread-count/` | Tus notificaciones (paginadas, `?unread=1`) · cuántas sin leer |
| POST | `/notifications/{id}/read/` · `/notifications/read-all/` | Marcar una (solo las tuyas) o todas como leídas |
| GET | `/groups/{id}/export/csv/` · `/export/pdf/` | Historial como archivo; filtros opcionales `from`, `to`, `round_status`, `contribution_status` |
| GET · POST | `/rounds/{id}/` · `/rounds/{id}/close/` | Detalle · cerrar ronda (administrador) |
| PATCH | `/contributions/{id}/` | Cambiar el estado de un aporte |
| POST | `/contributions/{id}/fee/` | El administrador marca la multa como `cobrada`, `perdonada` o `pendiente` |
| GET | `/push/public-key/` | Clave pública de los recordatorios y si están activados en el servidor |
| POST | `/push/subscribe/` · `/push/unsubscribe/` | Activar o desactivar los recordatorios en un móvil |
| GET · POST | `/push/devices/` · `/push/test/` | Móviles con recordatorios · enviar un aviso de prueba |
| GET | `/dashboard/` | Próximo pago y cobro, multas pendientes y totales |

Los permisos se validan siempre en Django: quien no pertenece a un grupo recibe 404 (no se pueden sondear ids), y las reglas de negocio responden `{"detail": "...", "code": "..."}` con 400, 403 o 409.

## Privacidad y accesibilidad

- **Sin cookies ni rastreo.** La app no usa cookies, analítica ni recursos de terceros (las fuentes van incluidas), así que no necesita banner de cookies. Solo guarda en el navegador la sesión (`pasanaku-tokens`) y el tema (`pasanaku-theme`), que son imprescindibles o elegidos por la persona. **Si algún día añades analítica o publicidad, hará falta un aviso de consentimiento previo.**
- **Política de privacidad** en `/privacy`, que hay que aceptar al registrarse (se guarda la fecha). Es una plantilla para un proyecto personal: revísala con un profesional si el uso crece.
- **Recordatorios push:** se guarda solo la dirección del servicio de notificaciones del navegador y sus claves de cifrado, para poder avisar a ese móvil. Se borran al desactivarlos, al cerrar sesión o al borrar la cuenta, y la política de privacidad lo explica.
- **Derechos RGPD** desde «Mi cuenta» (`/account`): descargar todos los datos (art. 15 y 20), corregir el nombre y el teléfono (art. 16) y borrar la cuenta (art. 17). Borrar anonimiza la cuenta («Usuario eliminado») y conserva las rondas y aportes de los grupos sin identidad, porque también son de los demás participantes. No se puede borrar mientras se participe en un pasanaku sin terminar.
- **Accesibilidad:** revisada con `axe-core` (WCAG 2.2 AA y buenas prácticas) en todas las pantallas, en tema claro y oscuro y en móvil, sin violaciones; todos los pares de colores de la paleta cumplen contraste AA.

## Diseño

Las decisiones de diseño están en [`design-system/pasanaku/MASTER.md`](design-system/pasanaku/MASTER.md). El elemento central es la **rueda de turnos**, un anillo con un segmento por participante.

## Despliegue

Publicado en Vercel (cuenta `flores9`) con la base de datos en Supabase; cada `git push` a `main` redespliega:

| Pieza | Dónde |
|---|---|
| Frontend | proyecto `pasanaku-web` (raíz `frontend`), https://pasanaku-web.vercel.app |
| API | proyecto `pasanaku-api` (raíz `backend`, Django), https://pasanaku-api.vercel.app |
| Base de datos | Supabase, esquema `pasanaku` con su propio rol (`pasanaku_app`); la contraseña solo está en las variables de Vercel y en `backend/.env.production.local` (fuera de Git) |
| Recordatorios | GitHub Actions `recordatorios.yml`, cada día a las 07:00 UTC (también a mano desde la pestaña Actions) |

- Las variables de producción están en Vercel (API: `SECRET_KEY`, `DATABASE_URL`, `DEBUG`, `CORS_ALLOWED_ORIGINS`, `FRONTEND_URL`, `VAPID_*`, `ADMIN_URL`; frontend: `VITE_API_URL`, `VITE_CONTROLLER_NAME`, `VITE_CONTACT_EMAIL`). Las de `VITE_*` se incrustan al compilar: si las cambias, hay que redesplegar.
- El panel de administración está en una dirección propia (`ADMIN_URL`), no en `/admin/`.
- Migraciones: desde `backend/`, con `DATABASE_URL` apuntando a producción (`set -a; . ./.env.production.local; set +a; python manage.py migrate`).
- Los correos de producción necesitan un servidor SMTP: añade `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` y `DEFAULT_FROM_EMAIL` en Vercel y como secretos del repositorio. Sin ellos, el comando no envía ni registra correos (los avisos de la app sí se crean).
- Si cambia la URL de la API, actualiza `connect-src` en `frontend/vercel.json`.
