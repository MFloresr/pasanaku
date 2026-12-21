/**
 * Guías paso a paso de Pasanaku con Driver.js. Cada pantalla tiene la suya; el botón «Guía» de la cabecera
 * arranca la de la pantalla en la que estás. Driver.js se descarga solo al pulsar (import dinámico).
 * Solo se enseñan los pasos cuyo elemento está en pantalla (p. ej. la rueda solo existe con el pasanaku en marcha).
 */
type Lado = 'top' | 'bottom' | 'left' | 'right'
/** Un selector CSS, o una función que devuelve el elemento (para elegir entre el menú de escritorio y el del móvil). */
type Objetivo = string | (() => Element | null)

interface Paso {
  el: Objetivo
  titulo: string
  texto: string
  lado?: Lado
}

const visible = (e: Element | null): e is HTMLElement => !!e && (e as HTMLElement).getClientRects().length > 0
const primeroVisible = (selector: string): Objetivo => () => [...document.querySelectorAll(selector)].find(visible) ?? null
const seccion = (id: string): Objetivo => () => document.getElementById(id)?.closest('section') ?? null

// ——— Pasos de la cabecera (están en todas las pantallas con sesión) ———
const MENU: Paso = { el: primeroVisible('[data-guia="menu"]'), titulo: 'Tu menú', texto: 'Inicio con tu resumen, «Mis pasanakus» con todos tus grupos y «Unirme» para entrar con el código que te pase un administrador.', lado: 'bottom' }
const AVISOS: Paso = { el: '[data-guia="avisos"]', titulo: 'Avisos', texto: 'Aquí te contamos cuándo vence un aporte, cuándo te toca cobrar y lo que pasa en tus grupos.', lado: 'bottom' }
const TEMA: Paso = { el: '[data-guia="tema"]', titulo: 'Claro u oscuro', texto: 'Cambia el aspecto de la app. Se recuerda en este dispositivo.', lado: 'bottom' }
const INSTALAR: Paso = { el: '[data-guia="instalar"]', titulo: 'Instálala como app', texto: 'Añade Pasanaku a tu pantalla de inicio y ábrela como cualquier app, sin barra del navegador. Este paso solo aparece si tu dispositivo permite instalarla.', lado: 'bottom' }
const CUENTA: Paso = { el: '[data-guia="cuenta"]', titulo: 'Tu cuenta', texto: 'Tu nombre visible, los recordatorios en este móvil, descargar tus datos y borrar la cuenta.', lado: 'bottom' }
const CABECERA = [MENU, AVISOS, TEMA, INSTALAR, CUENTA]

const GUIAS: Record<string, Paso[]> = {
  dashboard: [
    { el: seccion('next-pay'), titulo: 'Tu próximo aporte', texto: 'Cuánto, para qué grupo y cuándo toca pagar. Si ya vas con retraso, aquí se ve en rojo.', lado: 'bottom' },
    { el: seccion('next-collect'), titulo: 'Tu próximo cobro', texto: 'Cuándo te toca cobrar el pozo y cuánto será.', lado: 'bottom' },
    { el: seccion('fees-pend'), titulo: 'Multas pendientes', texto: 'Aportes con retraso. Las multas se pagan al administrador, fuera de la app, y él las marca como cobradas.', lado: 'top' },
    { el: seccion('my-groups'), titulo: 'Acceso rápido', texto: 'Tus grupos activos. Entra en uno para ver la rueda de turnos y los aportes de la ronda.', lado: 'top' },
    ...CABECERA,
  ],
  groups: [
    { el: 'h1', titulo: 'Tus pasanakus', texto: 'Los grupos que administras y en los que participas.', lado: 'bottom' },
    { el: 'a[href="/groups/new"]', titulo: 'Crear uno nuevo', texto: 'Tú pones el nombre, el aporte y la frecuencia; después invitas a los participantes con un enlace.', lado: 'bottom' },
    { el: 'a[href="/join"]', titulo: 'Unirte con un código', texto: 'Si alguien te pasó un código de invitación, aquí entras al grupo.', lado: 'bottom' },
    { el: '[aria-label="Filtrar por estado"]', titulo: 'Filtros', texto: 'Mira solo los que están en marcha, en preparación o terminados.', lado: 'bottom' },
    ...CABECERA,
  ],
  'group-new': [
    { el: 'form', titulo: 'Los datos del grupo', texto: 'Nombre, aporte por ronda, moneda, frecuencia, fecha de inicio y número de participantes. Después de crearlo invitas a la gente y fijas el orden de cobro.', lado: 'top' },
    ...CABECERA,
  ],
  join: [
    { el: 'form', titulo: 'Entra con el código', texto: 'Escribe el código que te mandó el administrador. Si abriste su enlace, ya viene rellenado.', lado: 'top' },
    ...CABECERA,
  ],
  group: [
    { el: 'h1', titulo: 'El grupo', texto: 'El nombre y el estado: en preparación, en marcha o terminado.', lado: 'bottom' },
    { el: 'dl', titulo: 'Lo esencial', texto: 'Aporte por ronda, frecuencia, cuántos participantes hay y cuándo empieza.', lado: 'bottom' },
    { el: seccion('invite'), titulo: 'Invita a los participantes', texto: 'Manda el enlace por el chat: quien lo abra entra directo a unirse al grupo.', lado: 'top' },
    { el: seccion('people-draft'), titulo: 'Participantes y orden de cobro', texto: 'El administrador ordena los turnos de cobro antes de empezar.', lado: 'top' },
    { el: seccion('start'), titulo: 'Iniciar el pasanaku', texto: 'Cuando el grupo está completo y el orden es el bueno, se inicia. Desde ese momento las rondas ya corren.', lado: 'top' },
    { el: seccion('wheel'), titulo: 'La rueda de turnos', texto: 'Quién cobra en cada ronda. El segmento resaltado es el turno actual.', lado: 'top' },
    { el: '[role="group"][aria-label="Más información del grupo"]', titulo: 'Historial, participantes y actividad', texto: 'El historial de rondas, quién pagó cada aporte y lo último que ha pasado en el grupo.', lado: 'top' },
    ...CABECERA,
  ],
  account: [
    { el: seccion('a-datos'), titulo: 'Tus datos', texto: 'El nombre visible es el que ven los demás participantes. El teléfono solo lo ves tú.', lado: 'top' },
    { el: seccion('a-avisos'), titulo: 'Recordatorios en este móvil', texto: 'Actívalos para que te avisemos de cada aporte y de tu cobro, aunque la app esté cerrada.', lado: 'top' },
    { el: seccion('a-descargar'), titulo: 'Tus datos, tuyos', texto: 'Descarga una copia de todo lo que Pasanaku guarda sobre ti.', lado: 'top' },
    ...CABECERA,
  ],
  notifications: [
    { el: 'h1', titulo: 'Notificaciones', texto: 'Todo lo que te hemos avisado, para que no se pierda nada. Toca una para ir al grupo.', lado: 'bottom' },
    ...CABECERA,
  ],
}

/** ¿Hay guía para esta pantalla? (el botón «Guía» solo se enseña si la hay) */
export const hayGuia = (nombreRuta: unknown) => typeof nombreRuta === 'string' && nombreRuta in GUIAS

const COLORES = ['--color-base-100', '--color-base-content', '--color-primary', '--color-primary-content', '--color-base-300']

export async function iniciarGuia(nombreRuta: unknown): Promise<void> {
  if (!hayGuia(nombreRuta)) return
  const [{ driver }] = await Promise.all([import('driver.js'), import('driver.js/dist/driver.css')])

  const pasos = GUIAS[nombreRuta as string]
    .map((p) => ({ p, elemento: typeof p.el === 'string' ? document.querySelector(p.el) : p.el() }))
    .filter((x) => visible(x.elemento))
    .map(({ p, elemento }) => ({
      element: elemento as Element,
      popover: { title: p.titulo, description: p.texto, side: p.lado ?? 'bottom', align: 'center' as const },
    }))
  if (pasos.length === 0) return

  // El globo cuelga de <body>: ahí no llegan las variables del tema de DaisyUI que viven en <html>, así que se copian
  const raiz = getComputedStyle(document.documentElement)
  for (const c of COLORES) document.body.style.setProperty(c, raiz.getPropertyValue(c))
  const sinMovimiento = matchMedia('(prefers-reduced-motion: reduce)').matches

  driver({
    steps: pasos,
    showProgress: true,
    progressText: '{{current}} de {{total}}',
    nextBtnText: 'Siguiente',
    prevBtnText: 'Anterior',
    doneBtnText: 'Entendido',
    closeBtnLabel: 'Cerrar la guía',
    popoverClass: 'guia-pasanaku',
    animate: !sinMovimiento,
    smoothScroll: !sinMovimiento,
    stagePadding: 6,
    stageRadius: 14,
    overlayOpacity: 0.62,
    onDestroyed: () => {
      for (const c of COLORES) document.body.style.removeProperty(c)
    },
  }).drive()
}
