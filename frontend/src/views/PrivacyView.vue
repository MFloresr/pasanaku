<script setup lang="ts">
import Icon from '@/components/Icon.vue'
import { useAuthStore } from '@/stores/auth'
import { githubClientId, googleClientId } from '@/utils/oauth'

const auth = useAuthStore()
const controller = import.meta.env.VITE_CONTROLLER_NAME as string | undefined
const contact = import.meta.env.VITE_CONTACT_EMAIL as string | undefined
const social = !!(googleClientId() || githubClientId())
</script>

<template>
  <!-- Logged in, the app layout already provides <main>; logged out this page is its own main landmark -->
  <component :is="auth.isLoggedIn ? 'div' : 'main'" :class="auth.isLoggedIn ? '' : 'min-h-dvh bg-base-200 px-4 py-8'">
    <div :class="auth.isLoggedIn ? '' : 'mx-auto max-w-2xl'">
      <RouterLink :to="auth.isLoggedIn ? '/dashboard' : '/login'" class="btn btn-ghost -ml-3 min-h-11">
        <Icon name="back" /> {{ auth.isLoggedIn ? 'Volver a la app' : 'Volver a entrar' }}
      </RouterLink>

      <article class="mt-2 max-w-2xl">
        <h1 class="text-3xl font-bold">Política de privacidad</h1>
        <p class="mt-1 text-sm text-base-content/70">Última actualización: 13 de diciembre de 2026</p>

        <p v-if="!controller || !contact" class="mt-4 rounded-[10px] border border-warning bg-base-100 p-3 text-sm" role="note">
          <strong>Pendiente de completar:</strong> quien publique esta aplicación debe indicar su nombre y su correo de contacto en
          <code>VITE_CONTROLLER_NAME</code> y <code>VITE_CONTACT_EMAIL</code> antes de abrirla al público.
        </p>

        <section class="mt-6" aria-labelledby="p-quien">
          <h2 id="p-quien" class="text-xl font-bold">Quién es el responsable</h2>
          <p class="mt-2">
            El responsable del tratamiento es <strong>{{ controller || '[pendiente]' }}</strong>. Puedes escribirle a
            <a v-if="contact" :href="`mailto:${contact}`" class="link link-primary">{{ contact }}</a><span v-else>[correo pendiente]</span>
            para cualquier cuestión sobre tus datos.
          </p>
        </section>

        <section class="mt-6" aria-labelledby="p-que">
          <h2 id="p-que" class="text-xl font-bold">Qué datos tratamos y para qué</h2>
          <p class="mt-2">Pasanaku sirve para organizar turnos y aportes de un grupo de ahorro rotativo. <strong>No maneja dinero</strong>: no hay pagos ni datos bancarios. Tratamos:</p>
          <ul class="mt-2 list-disc space-y-1 pl-6">
            <li><strong>Tu cuenta:</strong> usuario, correo, nombre visible y contraseña (guardada cifrada, nunca en claro). Opcionalmente, teléfono y enlace a una imagen de perfil.</li>
            <li v-if="social"><strong>Si entras con Google o GitHub:</strong> nos envían tu nombre, tu correo verificado y un identificador de tu cuenta. No recibimos tu contraseña de esos servicios ni publicamos nada en ellos.</li>
            <li><strong>Si activas la verificación en dos pasos:</strong> la clave que compartes con tu app de autenticación (guardada cifrada) y la huella de tus códigos de recuperación.</li>
            <li><strong>Tu participación en grupos:</strong> a qué grupos perteneces, tu turno de cobro, tus aportes (importe, estado y fechas) y quién los registró.</li>
            <li><strong>Un registro de actividad</strong> de cada grupo, con usuario y fecha, para que todos los participantes puedan ver qué ha pasado.</li>
            <li><strong>Las multas por retraso</strong> que se hayan calculado en tus aportes, según las reglas de cada grupo, y si el administrador las dio por cobradas o las perdonó.</li>
            <li><strong>Si activas los recordatorios en un móvil:</strong> la dirección del servicio de notificaciones de ese navegador y las claves de cifrado que permiten enviarle avisos. Solo sirven para eso y se borran al desactivar los recordatorios, al cerrar sesión o al borrar tu cuenta.</li>
            <li><strong>Tus notificaciones:</strong> los avisos de la campana (pagos, turnos, rondas) y si los has leído, y un registro de los correos de recordatorio que te hemos enviado, para no repetirlos. Los correos van a la dirección de tu cuenta, solo con información de tus grupos, y solo los ve tu proveedor de correo y el nuestro.</li>
            <li><strong>La fecha en que aceptaste esta política.</strong></li>
          </ul>
          <p class="mt-2">
            Los usamos para darte el servicio que has pedido al crear la cuenta (base jurídica: ejecución del servicio, art. 6.1.b del RGPD) y para mantener un registro fiable de cada
            grupo (interés legítimo de los participantes, art. 6.1.f). No usamos tus datos para publicidad, ni para perfilarte, ni para tomar decisiones automáticas.
          </p>
        </section>

        <section class="mt-6" aria-labelledby="p-quien-ve">
          <h2 id="p-quien-ve" class="text-xl font-bold">Quién ve tus datos</h2>
          <ul class="mt-2 list-disc space-y-1 pl-6">
            <li>Los <strong>demás participantes de tus grupos</strong> ven tu nombre visible, tu turno y el estado de tus aportes. El <strong>administrador</strong> del grupo también ve el registro de actividad.</li>
            <li>Tu correo y tu teléfono <strong>no</strong> se muestran a otros participantes.</li>
            <li v-if="social">Si usas el acceso con Google o GitHub, esa empresa sabe que has entrado en Pasanaku y trata esos datos según su propia política.</li>
            <li>No cedemos tus datos a terceros ni los usamos con herramientas de analítica o publicidad.</li>
            <li>Los avisos al móvil pasan por el servicio de notificaciones de tu navegador (Google, Apple, Microsoft o Mozilla, según el dispositivo). El contenido viaja cifrado y solo tu móvil puede leerlo.</li>
            <li>Los datos se guardan en la base de datos de esta instalación. El proveedor de alojamiento que use quien publique la aplicación actúa como encargado del tratamiento.</li>
          </ul>
        </section>

        <section class="mt-6" aria-labelledby="p-cookies">
          <h2 id="p-cookies" class="text-xl font-bold">Cookies y datos en tu navegador</h2>
          <p class="mt-2"><strong>Pasanaku no usa cookies ni herramientas de seguimiento</strong>, y no carga recursos de terceros (las fuentes se sirven desde la propia aplicación)<template v-if="social">, salvo el botón de Google en las pantallas «Entrar» y «Crear cuenta»: se descarga desde Google, que recibe tu dirección IP y datos de tu navegador y puede usar sus propias cookies</template>. Solo guarda en tu navegador, en el almacenamiento local:</p>
          <ul class="mt-2 list-disc space-y-1 pl-6">
            <li><code>pasanaku-tokens</code>: tu sesión, para que no tengas que entrar en cada pantalla. Es imprescindible para el servicio y se borra al salir.</li>
            <li v-if="social"><code>pasanaku-oauth</code> (solo mientras dura la pestaña): un código aleatorio para comprobar que la respuesta de GitHub es para ti.</li>
            <li><code>pasanaku-theme</code>: el tema claro u oscuro que elijas.</li>
            <li><code>pasanaku-push-nudge</code>: que has dicho «ahora no» a la invitación de activar los recordatorios.</li>
          </ul>
          <p class="mt-2">El navegador también registra un pequeño programa de la propia app (<code>/sw.js</code>) que permite instalarla y abrir una página de «sin conexión». Solo guarda en caché los archivos de la aplicación (código, estilos, fuentes e iconos); <strong>nunca guarda respuestas de la API ni tus datos</strong>. Si activas los recordatorios, también muestra las notificaciones. Por ser estrictamente necesarios o elegidos por ti, no hace falta pedirte consentimiento para ello.</p>
        </section>

        <section class="mt-6" aria-labelledby="p-cuanto">
          <h2 id="p-cuanto" class="text-xl font-bold">Cuánto tiempo los guardamos</h2>
          <p class="mt-2">
            Mientras tengas la cuenta. Si la borras, tu usuario, correo, nombre, teléfono e imagen se eliminan y tu cuenta pasa a ser «Usuario eliminado». Las rondas y los aportes de un grupo se
            conservan sin tu identidad, porque también pertenecen a los demás participantes del grupo.
          </p>
        </section>

        <section class="mt-6" aria-labelledby="p-derechos">
          <h2 id="p-derechos" class="text-xl font-bold">Tus derechos</h2>
          <ul class="mt-2 list-disc space-y-1 pl-6">
            <li><strong>Acceso y portabilidad:</strong> descarga todos tus datos en un archivo desde <RouterLink to="/account" class="link link-primary">Mi cuenta</RouterLink>.</li>
            <li><strong>Rectificación:</strong> cambia tu nombre y tu teléfono en Mi cuenta.</li>
            <li><strong>Supresión:</strong> borra tu cuenta desde Mi cuenta. No se puede mientras participes en un pasanaku sin terminar, para no dejar a tu grupo a medias; la app te dice cuáles son.</li>
            <li><strong>Limitación y oposición:</strong> escribe al responsable.</li>
            <li>Si crees que no tratamos bien tus datos, puedes reclamar ante la Agencia Española de Protección de Datos (<a href="https://www.aepd.es" class="link" rel="noopener" target="_blank">aepd.es</a>).</li>
          </ul>
        </section>

        <p class="mt-8 text-sm text-base-content/70">Este texto es una plantilla para un proyecto personal y no sustituye el asesoramiento de un profesional.</p>
      </article>
    </div>
  </component>
</template>
