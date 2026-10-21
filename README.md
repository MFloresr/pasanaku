# Pasanaku

Aplicación web para organizar **pasanakus**: grupos de ahorro rotativo en los que varias personas aportan una cantidad fija cada cierto tiempo y, en cada ronda, una de ellas recibe el total reunido.

> **Pasanaku no maneja dinero.** No hay pasarelas de pago ni datos bancarios. La app solo organiza los turnos, registra cada aporte como «pendiente», «pagado» o «retrasado» y muestra el estado del grupo. El dinero se entrega fuera de la app.

## Cómo funciona un pasanaku

1. Una persona crea el grupo y es su **administrador**: fija el nombre, el importe que aporta cada participante, la moneda (EUR por defecto), la frecuencia (semanal, quincenal o mensual), la fecha de la primera ronda y el máximo de participantes.
2. El administrador comparte el **código de invitación**; los demás se unen con él desde «Unirse». Nadie puede unirse dos veces.
3. Antes de empezar se puede definir el **orden de cobro** a mano o dejar que se sortee. Hacen falta al menos 2 participantes.
4. Al **iniciar** el pasanaku se crean tantas rondas como participantes. Cada ronda tiene un beneficiario y un aporte por participante (el beneficiario también aporta).
5. En la ronda en curso se marcan los aportes como pagados (solo el administrador, o cada participante el suyo si el administrador lo permite).
6. Cuando **todos** los aportes están pagados, el administrador **cierra la ronda**: el beneficiario queda registrado como cobrador y empieza la siguiente. No se pueden saltar rondas ni cerrar una con aportes pendientes o retrasados.
7. Tras la última ronda el grupo pasa a «finalizado». Una vez iniciado, nadie puede abandonar el grupo; el administrador solo puede cancelarlo antes de iniciarlo.
8. Todo queda en el **registro de actividad** con usuario y fecha, y el **historial** muestra todas las rondas, beneficiarios, aportes y fechas.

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

**`frontend/.env`**

| Variable | Descripción |
|---|---|
| `VITE_API_URL` | URL de la API, acabada en `/api/v1`. |
| `VITE_CONTROLLER_NAME`, `VITE_CONTACT_EMAIL` | Quién es el responsable de los datos; se muestran en la política de privacidad. **Rellénalos antes de publicar la app**; mientras estén vacíos, la política avisa de que están pendientes. |

Ninguno de los archivos `.env` se sube a Git.

## Comandos útiles

```bash
# Backend (desde backend/)
python manage.py createsuperuser        # crea un superusuario (te pide los datos; no hay credenciales en el código)
pytest                                  # 79 pruebas, con SQLite en memoria (no necesita Docker)
pytest --ds=config.settings             # las mismas pruebas contra PostgreSQL
python manage.py update_round_statuses  # marca como «retrasado» los aportes pendientes cuya ronda ya pasó
python manage.py seed_demo_data         # datos de ejemplo (--password o DEMO_PASSWORD; si no, genera una y la muestra una vez; --reset para recrearlos)

# Frontend (desde frontend/)
npm test                                # Vitest (25 pruebas)
npm run build                           # comprobación de tipos y compilación
```

### Datos de ejemplo

`seed_demo_data` crea el administrador `demo_admin` y tres usuarios más (`demo_luis`, `demo_marta`, `demo_pedro`), con:

- un grupo **sin iniciar** con 4 participantes, listo para iniciar;
- un grupo **en marcha** con la ronda 1 cerrada y la ronda 2 en curso, con aportes en los tres estados.

Son cuentas solo para desarrollo local.

### Tareas programadas

`update_round_statuses` está pensado para ejecutarse una vez al día con cron, por ejemplo:

```
0 6 * * *  cd /ruta/backend && .venv/bin/python manage.py update_round_statuses
```

Nunca cierra una ronda: solo el administrador lo hace. No hay Celery, Redis ni correos automáticos todavía; la lógica está en `pasanaku/services.py` (`mark_late_contributions`) para poder enchufarla más adelante.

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
| GET · POST | `/rounds/{id}/` · `/rounds/{id}/close/` | Detalle · cerrar ronda (administrador) |
| PATCH | `/contributions/{id}/` | Cambiar el estado de un aporte |
| GET | `/dashboard/` | Próximo pago y cobro, y totales |

Los permisos se validan siempre en Django: quien no pertenece a un grupo recibe 404 (no se pueden sondear ids), y las reglas de negocio responden `{"detail": "...", "code": "..."}` con 400, 403 o 409.

## Privacidad y accesibilidad

- **Sin cookies ni rastreo.** La app no usa cookies, analítica ni recursos de terceros (las fuentes van incluidas), así que no necesita banner de cookies. Solo guarda en el navegador la sesión (`pasanaku-tokens`) y el tema (`pasanaku-theme`), que son imprescindibles o elegidos por la persona. **Si algún día añades analítica o publicidad, hará falta un aviso de consentimiento previo.**
- **Política de privacidad** en `/privacy`, que hay que aceptar al registrarse (se guarda la fecha). Es una plantilla para un proyecto personal: revísala con un profesional si el uso crece.
- **Derechos RGPD** desde «Mi cuenta» (`/account`): descargar todos los datos (art. 15 y 20), corregir el nombre y el teléfono (art. 16) y borrar la cuenta (art. 17). Borrar anonimiza la cuenta («Usuario eliminado») y conserva las rondas y aportes de los grupos sin identidad, porque también son de los demás participantes. No se puede borrar mientras se participe en un pasanaku sin terminar.
- **Accesibilidad:** revisada con `axe-core` (WCAG 2.2 AA y buenas prácticas) en todas las pantallas, en tema claro y oscuro y en móvil, sin violaciones; todos los pares de colores de la paleta cumplen contraste AA.

## Diseño

Las decisiones de diseño están en [`design-system/pasanaku/MASTER.md`](design-system/pasanaku/MASTER.md). El elemento central es la **rueda de turnos**, un anillo con un segmento por participante.
