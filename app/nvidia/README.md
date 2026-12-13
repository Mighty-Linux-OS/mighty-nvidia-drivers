# NVIDIA Drivers — Mighty

Detección Debian y ventana GTK4/libadwaita, con detalles expandibles y copia
de log. **Estado 20 de octubre:** backend real incluido en la ISO 0.4,
con Polkit, APT interactivo, cabeceras del kernel actual, DKMS y pasos de MOK.
En KVM se comprobó el estado sin GPU; **la instalación física no está validada**.
La 0.3 y los portables sin helper conservan detección de solo lectura.

## Funcionamiento

1. Detectar ejecuta `nvidia-detect` en modo solo lectura. Distingue detector
   ausente, GPU ausente, recomendación única y salida no admitida/ambigua.
2. El botón instalar solo se habilita si existe el helper instalado de Mighty,
   propiedad de root y sin escritura de grupo/otros. El portable sin ese helper
   se mantiene de solo lectura. Los modos demo nunca invocan el helper.
3. Una confirmación abre GNOME Terminal, ya incluida. La autenticación se hace
   por Polkit; APT/debconf y, si corresponde, MOK preguntan en la Terminal.
   La ventana muestra en paralelo la salida, expandible/plegable. No se agrega
   VTE, AptKit, XApp ni un toolkit adicional para incrustar una terminal.
4. El helper **sin argumentos** vuelve a detectar y valida Debian 13, estado
   dpkg, candidato Debian firmado de Trixie y cabeceras del kernel en ejecución.
   No selecciona ramas Ubuntu, repositorios NVIDIA externos o backports.
   Aborta si faltan cabeceras/candidato, hay una retirada de paquetes o una
   recomendación múltiple/no admitida. No instala un driver universal.
5. Actualiza índices, simula el plan y pide la confirmación normal de APT.
   No usa `-y`, acepta EULA ni automatiza respuestas de debconf. Un candado
   propio evita transacciones paralelas; nunca se borran locks de APT.
6. Después comprueba paquete configurado y NVIDIA DKMS instalado para ese
   kernel. No confunde paquete instalado con módulo activo después de reiniciar.
7. Con Secure Boot activo comprueba la clave pública DKMS; si falta enrolarla,
   explica y ofrece `mokutil --import /var/lib/dkms/mok.pub` de forma interactiva.
   La contraseña temporal se introduce en Terminal, no en el log de la app.
   Después se completa Enroll MOK al reiniciar. No desactiva Secure Boot.

Resultados distintos: paquete/DKMS instalado y reinicio pendiente (0),
enrolamiento programado y pendiente tras reinicio (20), clave aún no enrolada
ni programada (21), error/cancelación (otros). Nunca reinicia automáticamente.
En un fallo puede haber cambios parciales de APT: conservar salida, no afirmar
que no se modificó nada ni recomendar forzar locks. No cerrar Terminal durante
la configuración de paquetes o compilación DKMS. Cancelar antes de confirmar
APT es la salida normal si no se quiere continuar.

La GUI queda ocupada durante la transacción y permite plegar detalles. El
puente no privilegiado conserva log/resultado en un directorio privado en
`/tmp/mighty-nvidia-*`; root nunca recibe esa ruta, un paquete ni un comando
aportado por el usuario. El helper usa Python aislado y módulos instalados de
root. Polkit exige admin en sesión activa, no concede permiso a sesiones ajenas.

## Archivos y pruebas

- `mighty_nvidia.py`: detector/parser, GUI y demos explícitas.
- `backend.py`: helper fijo instalado como `/usr/local/lib/mighty/nvidia-helper`.
- `session.py`: puente de Terminal, sin privilegios, salida hacia la GUI.
- `scripts/stage-welcome.py`: staging del helper, política y programas.
- `tests/test_nvidia_preview.py`, `tests/test_nvidia_backend.py`: parser y lógica.

Evidencia de esta revisión: `artifacts/autonomous-refinement-2026-10-16/`.
Pruebas de lógica usan procesos simulados; los recorridos de GUI también se
identifican como demos/fixtures. No acreditan instalación de NVIDIA ni MOK en
hardware, ni el retorno exitoso después de reiniciar. Esos casos siguen para
la fase física, con 1050/4060 Ti y posible GT 710 según soporte real Debian.

Comandos de lectura/prueba:

```sh
/usr/bin/python3 app/nvidia/mighty_nvidia.py --detect-json
/usr/bin/python3 app/nvidia/mighty_nvidia.py --demo detected
```

También `--demo no-gpu`, `unsupported` y `error`; `--smoke-test` recorre esos
modos sin instalar. El formato del parser se contrastó con `nvidia-detect`
550.163.01-2 de Trixie. No se copió el detector; se utiliza su recomendación.
No se cambia a módulos abiertos por inferencia desde una captura Mint: la
recomendación debe coincidir con los paquetes de Debian disponibles.

## Pendiente

Prueba física de autenticación real, APT/debconf, compilación con el kernel de
Mighty, enrolamiento y reinicio con Secure Boot, confirmación del módulo activo
y recuperación de fallos. Con claves DKMS personalizadas o un kernel sin
cabeceras publicadas puede hacer falta atención manual; no forzar una receta
universal. La GUI EN/ES y el puente de sesión se ampliaron el 20/10 en fuente, sin ISO.
Pruebas con fixtures de SIGHUP/salida rota conservan log y resultado atómico,
sin reintentar. Queda validar el cierre real de GNOME Terminal durante APT/DKMS;
los fixtures no lo acreditan. Logs originales de herramientas conservan su idioma.
Detalles: `docs/IMPLEMENTACION-PERSONAL-2026-10-20.md`.

Referencias: [NVIDIA en Debian](https://wiki.debian.org/NvidiaGraphicsDrivers),
[DKMS y Secure Boot](https://wiki.debian.org/SecureBoot),
[pkexec](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html).
