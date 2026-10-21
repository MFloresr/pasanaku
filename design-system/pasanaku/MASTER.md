# Pasanaku · sistema de diseño (fuente de verdad)

Decidido con `frontend-design` + reglas de `ui-ux-pro-max`. La paleta y la tipografía sugeridas por la herramienta (morado/verde, Fira) se descartaron por genéricas.

## Idea
Un pasanaku es un círculo de gente que se turna. Lo memorable es **la rueda de turnos** (`TurnWheel.vue`): un segmento por participante; rondas cerradas rellenas, la ronda en curso en fucsia, en el centro quién cobra y cuántos aportes faltan. El resto es sobrio.

## Color (tokens semánticos, nunca hex suelto en componentes)
| Token | Claro | Oscuro | Uso |
|---|---|---|---|
| `--color-primary` (añil) | `#232A6B` | `#9AA6FF` | Botones principales, títulos |
| `--color-accent` (fucsia andino) | `#D6246E` | `#FF5C9A` | Solo la ronda en curso |
| `success` (quinua) | `#12806A` | `#3DD6B0` | Aporte pagado |
| `warning` (ají amarillo) | `#F5B700` | `#FFC83D` | Aporte pendiente (texto oscuro encima) |
| `error` (rocoto) | `#C8372D` | `#FF7A70` | Aporte retrasado, acciones destructivas |
| `base-100` / `base-200` | `#FFFFFF` / `#F5F6FA` | `#161A33` / `#0F1226` | Tarjetas / fondo |

El estado nunca se comunica solo con el color: cada insignia lleva icono y texto.

## Tipografía
- Títulos: **Bricolage Grotesque** (variable, ancho y peso con carácter).
- Texto e interfaz: **Instrument Sans**.
- Autoalojadas con `@fontsource-variable` (sin pedirlas a Google: privacidad y rendimiento).
- Base 16 px, interlineado 1.5, líneas de menos de 70 caracteres.

## Forma y movimiento
- Radios por jerarquía: tarjeta principal 20 px, tarjeta secundaria 14 px, controles 10 px, insignias en píldora.
- Una sola animación no pedida por el usuario: el trazado de la rueda al cargar (respeta `prefers-reduced-motion`). El resto responde a acciones (copiar, marcar, cerrar).
- Sin texto en mayúsculas espaciado, sin flechas en botones, sin acento en una sola palabra del titular.

## Reglas de interfaz
- Móvil primero; barra inferior con 3 destinos (Inicio, Grupos, Unirse); barra superior en escritorio.
- Objetivos táctiles ≥ 44 px; foco visible; iconos SVG (nunca emoji); `cursor-pointer` en lo pulsable.
- Confirmación antes de iniciar el pasanaku, cerrar una ronda o cambiar el orden.
- Toasts para éxito y error; esqueletos mientras carga; estados vacíos con una acción clara.
- Nada que sugiera que la app mueve dinero: los aportes se «marcan como pagados»; los textos dicen «el dinero se entrega fuera de la app».
- Textos de la interfaz en español; el código en inglés.
