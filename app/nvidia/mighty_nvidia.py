#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Debian NVIDIA detection and GTK4 UI; real installation uses a fixed helper.

Portable previews remain read-only unless the trusted installed helper exists.
Demo output is explicitly simulated and never invokes the privileged helper.
"""
from dataclasses import asdict, dataclass
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tempfile
from pathlib import Path


LANGUAGE = os.environ.get("LANG", "en")[:2]
TRANSLATIONS = {'NVIDIA Drivers': 'Controladores NVIDIA',
 'Check your NVIDIA graphics card': 'Revisá tu placa NVIDIA',
 'NVIDIA graphics drivers': 'Controladores gráficos NVIDIA',
 'Detect your graphics card and see the driver recommended by Debian.': 'Detectá tu placa gráfica y consultá '
                                                                        'el controlador recomendado por '
                                                                        'Debian.',
 'Show details': 'Mostrar detalles',
 'Hide details': 'Ocultar detalles',
 'Copy log': 'Copiar registro',
 'Detect NVIDIA GPU': 'Detectar GPU NVIDIA',
 'Exit': 'Salir',
 'User guide': 'Manual de uso',
 'About': 'Acerca de',
 'Install recommended drivers': 'Instalar controladores recomendados',
 'Checking your graphics card…': 'Comprobando tu placa gráfica…',
 ' APT and Secure Boot questions will appear in Terminal.': ' Las preguntas de APT y Secure Boot aparecerán '
                                                            'en Terminal.',
 ' The trusted installation helper is not installed; this preview only detects.': ' El asistente de '
                                                                                  'instalación confiable no '
                                                                                  'está instalado; esta '
                                                                                  'vista previa solo '
                                                                                  'detecta.',
 'Simulated installation': 'Instalación simulada',
 'Previewing driver installation': 'Vista previa de instalación del controlador',
 'No packages will be installed. You can show or hide the details while this preview runs.': 'No se '
                                                                                             'instalarán '
                                                                                             'paquetes. '
                                                                                             'Podés mostrar '
                                                                                             'u ocultar los '
                                                                                             'detalles '
                                                                                             'durante esta '
                                                                                             'simulación.',
 "Install Debian's recommended NVIDIA driver?": '¿Instalar el controlador NVIDIA recomendado por Debian?',
 'Administrator authentication is required. Review package changes and answer APT or Secure Boot questions in GNOME Terminal. Details are also shown here. Keep the terminal open until configuration finishes. No automatic restart.': 'Requiere '
                                                                                                                                                                                                                                        'autenticación '
                                                                                                                                                                                                                                        'de '
                                                                                                                                                                                                                                        'administrador. '
                                                                                                                                                                                                                                        'Revisá '
                                                                                                                                                                                                                                        'los '
                                                                                                                                                                                                                                        'cambios '
                                                                                                                                                                                                                                        'y '
                                                                                                                                                                                                                                        'respondé '
                                                                                                                                                                                                                                        'las '
                                                                                                                                                                                                                                        'preguntas '
                                                                                                                                                                                                                                        'de '
                                                                                                                                                                                                                                        'APT '
                                                                                                                                                                                                                                        'o '
                                                                                                                                                                                                                                        'Secure '
                                                                                                                                                                                                                                        'Boot '
                                                                                                                                                                                                                                        'en '
                                                                                                                                                                                                                                        'GNOME '
                                                                                                                                                                                                                                        'Terminal. '
                                                                                                                                                                                                                                        'Los '
                                                                                                                                                                                                                                        'detalles '
                                                                                                                                                                                                                                        'también '
                                                                                                                                                                                                                                        'aparecen '
                                                                                                                                                                                                                                        'aquí. '
                                                                                                                                                                                                                                        'Conservá '
                                                                                                                                                                                                                                        'la '
                                                                                                                                                                                                                                        'terminal '
                                                                                                                                                                                                                                        'abierta '
                                                                                                                                                                                                                                        'hasta '
                                                                                                                                                                                                                                        'terminar. '
                                                                                                                                                                                                                                        'Sin '
                                                                                                                                                                                                                                        'reinicio '
                                                                                                                                                                                                                                        'automático.',
 'Cancel': 'Cancelar',
 'Continue in Terminal': 'Continuar en Terminal',
 'Installation could not start': 'No se pudo iniciar la instalación',
 'GNOME Terminal or the installed session bridge is missing. No packages were changed.': 'Falta GNOME '
                                                                                         'Terminal o el '
                                                                                         'puente de sesión '
                                                                                         'instalado. No se '
                                                                                         'cambiaron '
                                                                                         'paquetes.',
 'Review and answer questions in Terminal': 'Revisá y respondé las preguntas en Terminal',
 'Installing the recommended driver': 'Instalando el controlador recomendado',
 'Authentication and package questions appear in Terminal. Do not close it during APT or DKMS. You can expand these details while it runs.': 'La '
                                                                                                                                             'autenticación '
                                                                                                                                             'y '
                                                                                                                                             'las '
                                                                                                                                             'preguntas '
                                                                                                                                             'de '
                                                                                                                                             'paquetes '
                                                                                                                                             'aparecen '
                                                                                                                                             'en '
                                                                                                                                             'Terminal. '
                                                                                                                                             'No '
                                                                                                                                             'la '
                                                                                                                                             'cierres '
                                                                                                                                             'durante '
                                                                                                                                             'APT '
                                                                                                                                             'o '
                                                                                                                                             'DKMS. '
                                                                                                                                             'Podés '
                                                                                                                                             'desplegar '
                                                                                                                                             'estos '
                                                                                                                                             'detalles '
                                                                                                                                             'mientras '
                                                                                                                                             'trabaja.',
 'Packages installed — restart needed': 'Paquetes instalados: falta reiniciar',
 'The package and DKMS checks passed. Restart when convenient, then verify the driver is active. No restart was requested automatically.': 'Las '
                                                                                                                                           'comprobaciones '
                                                                                                                                           'de '
                                                                                                                                           'paquetes '
                                                                                                                                           'y '
                                                                                                                                           'DKMS '
                                                                                                                                           'pasaron. '
                                                                                                                                           'Reiniciá '
                                                                                                                                           'cuando '
                                                                                                                                           'te '
                                                                                                                                           'convenga '
                                                                                                                                           'y '
                                                                                                                                           'verificá '
                                                                                                                                           'que '
                                                                                                                                           'el '
                                                                                                                                           'controlador '
                                                                                                                                           'esté '
                                                                                                                                           'activo. '
                                                                                                                                           'No '
                                                                                                                                           'se '
                                                                                                                                           'solicitó '
                                                                                                                                           'un '
                                                                                                                                           'reinicio '
                                                                                                                                           'automático.',
 'Packages installed — Secure Boot step pending': 'Paquetes instalados: falta un paso de Secure Boot',
 'Complete Enroll MOK after restarting.': 'Completá Enroll MOK después de reiniciar.',
 'The DKMS signing key still needs enrollment. Review the instructions in Terminal before restarting. Driver readiness is not verified.': 'Falta '
                                                                                                                                          'registrar '
                                                                                                                                          'la '
                                                                                                                                          'clave '
                                                                                                                                          'de '
                                                                                                                                          'firma '
                                                                                                                                          'DKMS. '
                                                                                                                                          'Revisá '
                                                                                                                                          'las '
                                                                                                                                          'instrucciones '
                                                                                                                                          'de '
                                                                                                                                          'Terminal '
                                                                                                                                          'antes '
                                                                                                                                          'de '
                                                                                                                                          'reiniciar. '
                                                                                                                                          'El '
                                                                                                                                          'controlador '
                                                                                                                                          'aún '
                                                                                                                                          'no '
                                                                                                                                          'está '
                                                                                                                                          'validado.',
 'Installation did not complete': 'La instalación no se completó',
 'Authentication may have been cancelled or APT/DKMS reported a problem. Some packages may have changed. Preserve the details; do not force-remove APT locks.': 'La '
                                                                                                                                                                'autenticación '
                                                                                                                                                                'pudo '
                                                                                                                                                                'cancelarse '
                                                                                                                                                                'o '
                                                                                                                                                                'APT/DKMS '
                                                                                                                                                                'informó '
                                                                                                                                                                'un '
                                                                                                                                                                'problema. '
                                                                                                                                                                'Algunos '
                                                                                                                                                                'paquetes '
                                                                                                                                                                'pueden '
                                                                                                                                                                'haber '
                                                                                                                                                                'cambiado. '
                                                                                                                                                                'Conservá '
                                                                                                                                                                'los '
                                                                                                                                                                'detalles; '
                                                                                                                                                                'no '
                                                                                                                                                                'fuerces '
                                                                                                                                                                'el '
                                                                                                                                                                'borrado '
                                                                                                                                                                'de '
                                                                                                                                                                'bloqueos '
                                                                                                                                                                'APT.',
 'Restart and verify': 'Reiniciar y verificar',
 'Review details': 'Revisar detalles',
 'Simulated installation failed': 'Falló la instalación simulada',
 'Preview finished': 'Vista previa terminada',
 'This is a simulated error. No changes were made.': 'Es un error simulado. No se hicieron cambios.',
 'No driver was installed. This preview does not require a restart.': 'No se instaló ningún controlador. '
                                                                      'Esta vista previa no necesita '
                                                                      'reiniciar.',
 'Simulated error': 'Error simulado',
 'Simulation complete': 'Simulación completada',
 'No NVIDIA GPU detected': 'No se detectó GPU NVIDIA',
 'NVIDIA GPU detected': 'Se detectó GPU NVIDIA',
 'Multiple NVIDIA GPUs detected': 'Se detectaron varias GPU NVIDIA',
 'No supported recommendation': 'Sin recomendación compatible',
 'Detection could not finish': 'No se pudo completar la detección',
 'Detection tool is not installed': 'El detector no está instalado',
 'Detection timed out': 'Se agotó el tiempo de detección',
 'Detection could not start': 'No se pudo iniciar la detección',
 'This computer does not need an NVIDIA driver. A virtual machine usually exposes a virtual graphics adapter.': 'Este '
                                                                                                                'equipo '
                                                                                                                'no '
                                                                                                                'necesita '
                                                                                                                'un '
                                                                                                                'controlador '
                                                                                                                'NVIDIA. '
                                                                                                                'Una '
                                                                                                                'máquina '
                                                                                                                'virtual '
                                                                                                                'suele '
                                                                                                                'mostrar '
                                                                                                                'un '
                                                                                                                'adaptador '
                                                                                                                'gráfico '
                                                                                                                'virtual.',
 'This prototype cannot safely choose a driver for multiple NVIDIA GPUs. No changes have been made.': 'Esta '
                                                                                                      'herramienta '
                                                                                                      'no '
                                                                                                      'puede '
                                                                                                      'elegir '
                                                                                                      'con '
                                                                                                      'seguridad '
                                                                                                      'un '
                                                                                                      'controlador '
                                                                                                      'para '
                                                                                                      'varias '
                                                                                                      'GPU '
                                                                                                      'NVIDIA. '
                                                                                                      'No se '
                                                                                                      'hicieron '
                                                                                                      'cambios.',
 'Debian did not provide a single supported driver recommendation. No changes have been made. See the details below.': 'Debian '
                                                                                                                       'no '
                                                                                                                       'proporcionó '
                                                                                                                       'una '
                                                                                                                       'recomendación '
                                                                                                                       'única '
                                                                                                                       'compatible. '
                                                                                                                       'No '
                                                                                                                       'se '
                                                                                                                       'hicieron '
                                                                                                                       'cambios. '
                                                                                                                       'Revisá '
                                                                                                                       'los '
                                                                                                                       'detalles.',
 'The detection tool returned an unexpected result. No changes have been made. See the details below.': 'El '
                                                                                                        'detector '
                                                                                                        'devolvió '
                                                                                                        'un '
                                                                                                        'resultado '
                                                                                                        'inesperado. '
                                                                                                        'No '
                                                                                                        'se '
                                                                                                        'hicieron '
                                                                                                        'cambios. '
                                                                                                        'Revisá '
                                                                                                        'los '
                                                                                                        'detalles.',
 'The graphics check took too long. No changes have been made.': 'La comprobación gráfica tardó demasiado. '
                                                                 'No se hicieron cambios.',
 'No changes have been made. See the details below.': 'No se hicieron cambios. Revisá los detalles.',
 'The nvidia-detect utility is missing. This does not mean that your graphics driver is missing. Mighty includes this small detection tool by default in the next image. For an older installation, install nvidia-detect from Debian, then detect again. No changes have been made.': 'Falta '
                                                                                                                                                                                                                                                                                       'nvidia-detect. '
                                                                                                                                                                                                                                                                                       'Eso '
                                                                                                                                                                                                                                                                                       'no '
                                                                                                                                                                                                                                                                                       'significa '
                                                                                                                                                                                                                                                                                       'que '
                                                                                                                                                                                                                                                                                       'falte '
                                                                                                                                                                                                                                                                                       'el '
                                                                                                                                                                                                                                                                                       'controlador '
                                                                                                                                                                                                                                                                                       'gráfico. '
                                                                                                                                                                                                                                                                                       'Mighty '
                                                                                                                                                                                                                                                                                       '0.4 '
                                                                                                                                                                                                                                                                                       'incluye '
                                                                                                                                                                                                                                                                                       'el '
                                                                                                                                                                                                                                                                                       'detector; '
                                                                                                                                                                                                                                                                                       'en '
                                                                                                                                                                                                                                                                                       'instalaciones '
                                                                                                                                                                                                                                                                                       'anteriores '
                                                                                                                                                                                                                                                                                       'instalalo '
                                                                                                                                                                                                                                                                                       'desde '
                                                                                                                                                                                                                                                                                       'Debian '
                                                                                                                                                                                                                                                                                       'y '
                                                                                                                                                                                                                                                                                       'volvé '
                                                                                                                                                                                                                                                                                       'a '
                                                                                                                                                                                                                                                                                       'detectar. '
                                                                                                                                                                                                                                                                                       'No '
                                                                                                                                                                                                                                                                                       'se '
                                                                                                                                                                                                                                                                                       'hicieron '
                                                                                                                                                                                                                                                                                       'cambios.',
 'Preview — all driver installation is simulated.': 'Vista previa: toda instalación está simulada.',
 'Driver installation requires administrator authentication and a restart.': 'Instalar el controlador '
                                                                             'requiere autenticación de '
                                                                             'administrador y reinicio.',
 'Detection only — the installed driver helper is not available here.': 'Solo detección: el asistente de '
                                                                        'instalación no está disponible '
                                                                        'aquí.',
 'Check your NVIDIA graphics': 'Revisá tu GPU NVIDIA'}


def T(text):
    if LANGUAGE != 'es': return text
    if text.startswith('The nvidia-detect utility is missing.'):
        return 'Falta nvidia-detect. Eso no significa que falte el controlador gráfico. Mighty 0.4 incluye el detector; en instalaciones anteriores instalalo desde Debian y volvé a detectar. No se hicieron cambios.'
    if text.startswith('Debian recommends ') and text.endswith(' for this graphics card.'):
        return 'Debian recomienda ' + text[len('Debian recommends '):-len(' for this graphics card.')] + ' para esta placa gráfica.'
    return TRANSLATIONS.get(text, text)


ALLOWED_PACKAGES = {"nvidia-driver", "nvidia-tesla-535-driver", "nvidia-open-driver"}
RECOMMENDATION = re.compile(
    r"It is recommended to install the\s*\n[ \t]+([^\n]+)\npackage\."
)


@dataclass(frozen=True)
class Detection:
    state: str
    title: str
    message: str
    package: str = ""
    output: str = ""


def support_report(result):
    """Minimal shareable report with no raw command output or account identifiers."""
    states = {'no-gpu', 'recommended', 'unsupported', 'error'}
    return {'tool': 'Mighty NVIDIA Drivers',
            'state': result.state if result and result.state in states else 'unknown',
            'recommended_package': result.package if result and result.package in ALLOWED_PACKAGES else None}


def parse_detection(output, returncode):
    """Parse Debian's English output, rejecting ambiguous/mixed GPU results."""
    if returncode == 0 and output.strip() == "No NVIDIA GPU detected.":
        return Detection("no-gpu", "No NVIDIA GPU detected",
                         "This computer does not need an NVIDIA driver. A virtual "
                         "machine usually exposes a virtual graphics adapter.", output=output)
    cards = re.split(r"\nChecking card:", output)
    if len(cards) > 2:
        return Detection("unsupported", "Multiple NVIDIA GPUs detected",
                         "This prototype cannot safely choose a driver for multiple "
                         "NVIDIA GPUs. No changes have been made.", output=output)
    recommended = RECOMMENDATION.findall(output)
    if (returncode == 0 and "Detected NVIDIA GPUs:" in output
            and len(recommended) == 1 and recommended[0].strip() in ALLOWED_PACKAGES):
        package = recommended[0].strip()
        return Detection("recommended", "NVIDIA GPU detected",
                         f"Debian recommends {package} for this graphics card.",
                         package=package, output=output)
    if "Detected NVIDIA GPUs:" in output and returncode in (0, 1):
        return Detection("unsupported", "No supported recommendation",
                         "Debian did not provide a single supported driver recommendation. "
                         "No changes have been made. See the details below.", output=output)
    return Detection("error", "Detection could not finish",
                     "The detection tool returned an unexpected result. "
                     "No changes have been made. See the details below.", output=output)


def detect():
    executable = shutil.which("nvidia-detect")
    if not executable:
        return Detection("missing", "Detection tool is not installed",
                         "The nvidia-detect utility is missing. This does not mean that "
                         "your graphics driver is missing. Mighty includes this small "
                         "detection tool by default in Mighty 0.4. For an older "
                         "installation, install nvidia-detect from Debian, then detect again. "
                         "No changes have been made.",
                         output="Detection utility missing: nvidia-detect\n"
                                "For older Mighty installations: sudo apt install nvidia-detect\n"
                                "This installs the detector, not an NVIDIA graphics driver.")
    try:
        completed = subprocess.run(
            [executable], capture_output=True, text=True, errors="replace", timeout=30,
            env={**os.environ, "LC_ALL": "C", "LANG": "C"}, check=False,
        )
        return parse_detection(completed.stdout + completed.stderr, completed.returncode)
    except subprocess.TimeoutExpired as exc:
        return Detection("error", "Detection timed out",
                         "The graphics check took too long. No changes have been made.",
                         output=str(exc))
    except OSError as exc:
        return Detection("error", "Detection could not start",
                         "No changes have been made. See the details below.", output=str(exc))


DEMO_OUTPUT = """Detected NVIDIA GPUs:
01:00.0 VGA compatible controller: NVIDIA Corporation [demonstration GPU]

Checking card: NVIDIA demonstration GPU
Your card is supported by the default drivers.
It is recommended to install the
    nvidia-driver
package.
"""


def demo_detection(scenario):
    if scenario == "no-gpu":
        return parse_detection("No NVIDIA GPU detected.\n", 0)
    if scenario == "unsupported":
        return parse_detection("Detected NVIDIA GPUs:\nChecking card: demonstration GPU\n"
                               "Uh oh. Your card is not supported by any driver version.\n", 1)
    return parse_detection(DEMO_OUTPUT, 0)


def demo_lines(fail=False):
    """Text-only fixture. Never launches APT, changes privileges or reboots."""
    for line in (
        "SIMULATION ONLY — no commands are being executed.",
        "Reading package lists... Done [simulated]",
        "Recommended package: nvidia-driver [simulated]",
        "Downloading driver packages... [simulated]",
        "Preparing driver packages... [simulated]",
    ):
        yield line
    if fail:
        yield "SIMULATED ERROR: the package download was interrupted."
    else:
        yield "Setting up nvidia-driver... [simulated]"
        yield "SIMULATION FINISHED — no driver was installed; no restart is needed."


def run_gui(options):
    # Import lazily so read-only detection and parser tests need no GUI libraries.
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib, Gtk, Gdk
    if not Gtk.init_check() or Gdk.Display.get_default() is None:
        raise RuntimeError("No graphical display available")

    def installed_backend():
        helper = Path('/usr/local/lib/mighty/nvidia-helper')
        try:
            info = helper.stat()
            return info.st_uid == 0 and not info.st_mode & 0o022 and helper.is_file()
        except OSError:
            return False

    class DriverWindow(Adw.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title=T('NVIDIA Drivers'))
            self.set_icon_name('mighty-nvidia')
            self.set_default_size(700, 390)
            self.busy = False
            self.result = None
            self.connect("close-request", lambda *_: self.busy)

            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            header = Adw.HeaderBar()
            menu = Gio.Menu()
            for name, label, callback in (
                ('help', T('User guide'), lambda *_: subprocess.Popen(['/usr/local/bin/mighty-manual'])),
                ('about', T('About'), lambda *_: Adw.AboutWindow(transient_for=self, modal=True,
                    application_name=self.get_title(), application_icon='mighty-nvidia', developer_name='Mighty').present()),
                ('close', T('Exit'), lambda *_: self.close()),
            ):
                action = Gio.SimpleAction.new(name, None)
                if name == 'help':
                    action.set_enabled(Path('/usr/local/bin/mighty-manual').is_file() and not options.demo)
                action.connect('activate', callback)
                self.add_action(action)
                menu.append(label, 'win.' + name)
            header.pack_end(Gtk.MenuButton(icon_name='open-menu-symbolic', menu_model=menu))
            header.set_title_widget(Adw.WindowTitle(title=T('NVIDIA Drivers'), subtitle="Mighty"))
            outer.append(header)
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
            for side in ("top", "bottom", "start", "end"):
                getattr(content, "set_margin_" + side)(24)
            outer.append(content)
            self.set_content(outer)

            self.banner = Gtk.Label(wrap=True, xalign=0)
            self.banner.add_css_class("dim-label")
            self.banner.set_text(T('Preview — all driver installation is simulated.')
                                 if options.demo else
                                 T('Driver installation requires administrator authentication and a restart.')
                                 if installed_backend() else
                                 T('Detection only — the installed driver helper is not available here.'))
            content.append(self.banner)
            icon = Gtk.Image.new_from_icon_name("video-display-symbolic")
            icon.set_pixel_size(48)
            content.append(icon)
            self.heading = Gtk.Label(label=T('Check your NVIDIA graphics'), wrap=True)
            self.heading.add_css_class("title-2")
            content.append(self.heading)
            self.message = Gtk.Label(label=T('Detect your graphics card and see the driver recommended by Debian.'), wrap=True, justify=Gtk.Justification.CENTER)
            content.append(self.message)

            self.progress = Gtk.ProgressBar(show_text=True, visible=False)
            content.append(self.progress)
            self.expander = Gtk.Expander(label=T('Show details'))
            self.expander.connect("notify::expanded", self.on_expanded)
            self.log = Gtk.TextView(editable=False, cursor_visible=False,
                                    monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
            self.log.set_top_margin(10)
            self.log.set_bottom_margin(10)
            self.log.set_left_margin(10)
            self.log.set_right_margin(10)
            self.buffer = self.log.get_buffer()
            self.tail = self.buffer.create_mark("tail", self.buffer.get_end_iter(), False)
            scroll = Gtk.ScrolledWindow(min_content_height=210, vexpand=True)
            scroll.set_child(self.log)
            scroll.add_css_class("view")
            scroll.add_css_class("frame")
            self.expander.set_child(scroll)
            content.append(self.expander)

            self.copy = Gtk.Button(label=T('Copy log'), halign=Gtk.Align.END)
            self.copy.connect("clicked", self.copy_log)
            self.copy.set_visible(False)
            content.append(self.copy)
            report = Gtk.Button(label='Revisar informe para soporte…' if os.environ.get('LANG', '').startswith('es') else 'Preview support report…')
            report.connect('clicked', self.preview_report)
            content.append(report)
            buttons = Gtk.Box(spacing=10)
            self.check = Gtk.Button(label=T('Detect NVIDIA GPU'))
            self.check.add_css_class("suggested-action")
            self.check.connect("clicked", self.check_gpu)
            buttons.append(self.check)
            buttons.append(Gtk.Box(hexpand=True))
            self.exit = Gtk.Button(label=T('Exit'))
            self.exit.connect("clicked", lambda *_: self.close())
            buttons.append(self.exit)
            self.install = Gtk.Button(label=T('Install recommended drivers'), sensitive=False)
            self.install.connect("clicked", self.install_demo)
            buttons.append(self.install)
            content.append(buttons)
            self.test_result = None

        def on_expanded(self, *_):
            expanded = self.expander.get_expanded()
            self.expander.set_label(T('Hide details') if expanded else T('Show details'))
            self.set_default_size(700, 660 if expanded else 390)

        def preview_report(self, *_):
            text = json.dumps(support_report(getattr(self, 'result', None)), ensure_ascii=False, indent=2)
            spanish = os.environ.get('LANG', '').startswith('es')
            dialog = Adw.MessageDialog.new(self, 'Informe para soporte' if spanish else 'Support report', text)
            dialog.add_response('close', 'Cerrar' if spanish else 'Close')
            dialog.add_response('copy', 'Copiar informe' if spanish else 'Copy report')
            dialog.set_close_response('close')
            dialog.connect('response', lambda _, answer: self.get_clipboard().set(text) if answer == 'copy' else None)
            dialog.present()

        def copy_log(self, *_):
            self.get_clipboard().set(self.buffer.get_text(
                self.buffer.get_start_iter(), self.buffer.get_end_iter(), False))

        def append_log(self, text):
            self.buffer.insert(self.buffer.get_end_iter(), text + "\n")
            # Keep the scroll callback off the worker thread and after relayout.
            GLib.idle_add(self.scroll_log)
            self.copy.set_visible(True)
            return False

        def scroll_log(self):
            self.log.scroll_mark_onscreen(self.tail)
            return False

        def check_gpu(self, *_):
            if self.busy:
                return
            self.busy = True
            self.check.set_sensitive(False)
            self.exit.set_sensitive(False)
            self.install.set_sensitive(False)
            self.buffer.set_text("")
            self.heading.set_text(T('Checking your graphics card…'))
            def work():
                result = demo_detection(options.demo) if options.demo else detect()
                GLib.idle_add(self.show_detection, result)
            threading.Thread(target=work, daemon=True).start()

        def show_detection(self, result):
            self.busy = False
            self.result = result
            self.check.set_sensitive(True)
            self.exit.set_sensitive(True)
            self.heading.set_text(T(result.title))
            self.message.set_text(T(result.message))
            if result.output:
                self.append_log(result.output.rstrip())
            self.install.set_sensitive(bool(result.package and (options.demo or installed_backend())))
            if result.package:
                self.check.remove_css_class("suggested-action")
                self.install.add_css_class("suggested-action")
                if not options.demo:
                    self.message.set_text(T(result.message) + (
                        T(' APT and Secure Boot questions will appear in Terminal.')
                        if installed_backend() else T(' The trusted installation helper is not installed; this preview only detects.')))
            if result.state in ("error", "unsupported"):
                self.expander.set_expanded(True)
            return False

        def install_demo(self, *_):
            if self.busy or not self.result or not self.result.package:
                return
            if not options.demo:
                self.confirm_install()
                return
            self.busy = True
            self.check.set_sensitive(False)
            self.exit.set_sensitive(False)
            self.install.set_sensitive(False)
            self.progress.set_visible(True)
            self.progress.set_text(T('Simulated installation'))
            self.heading.set_text(T('Previewing driver installation'))
            self.message.set_text(T('No packages will be installed. You can show or hide the details while this preview runs.'))
            lines = list(demo_lines(options.demo == "error"))
            def work():
                for index, line in enumerate(lines, 1):
                    time.sleep(0.35)
                    GLib.idle_add(self.append_log, line)
                    GLib.idle_add(self.progress.set_fraction, index / len(lines))
                GLib.idle_add(self.finish_demo)
            threading.Thread(target=work, daemon=True).start()

        def confirm_install(self):
            if not installed_backend():
                return
            dialog = Adw.MessageDialog.new(self, T("Install Debian's recommended NVIDIA driver?"),
                T('Administrator authentication is required. Review package changes and answer APT or Secure Boot questions in GNOME Terminal. Details are also shown here. Keep the terminal open until configuration finishes. No automatic restart.'))
            dialog.add_response("cancel", T('Cancel'))
            dialog.add_response("install", T('Continue in Terminal'))
            dialog.set_response_appearance("install", Adw.ResponseAppearance.SUGGESTED)
            dialog.set_close_response("cancel")
            dialog.connect("response", lambda _dialog, response: self.begin_install() if response == "install" else None)
            dialog.present()

        def begin_install(self):
            if self.busy or not installed_backend():
                return
            terminal = shutil.which("gnome-terminal")
            session_script = Path(__file__).with_name("session.py")
            if not terminal or not session_script.is_file():
                self.heading.set_text(T('Installation could not start'))
                self.message.set_text(T('GNOME Terminal or the installed session bridge is missing. No packages were changed.'))
                return
            self.session_dir = Path(tempfile.mkdtemp(prefix="mighty-nvidia-"))
            self.session_offset = 0
            self.session_started = time.monotonic()
            try:
                self.terminal_process = subprocess.Popen([terminal, "--wait", "--", "/usr/bin/python3",
                                                          str(session_script), str(self.session_dir)])
            except OSError as error:
                self.append_log(str(error))
                return
            self.busy = True
            for button in (self.check, self.exit, self.install):
                button.set_sensitive(False)
            self.progress.set_visible(True)
            self.progress.set_text(T('Review and answer questions in Terminal'))
            self.heading.set_text(T('Installing the recommended driver'))
            self.message.set_text(T('Authentication and package questions appear in Terminal. Do not close it during APT or DKMS. You can expand these details while it runs.'))
            GLib.timeout_add(300, self.poll_install)

        def poll_install(self):
            self.progress.pulse()
            log = self.session_dir / "output.log"
            try:
                if log.is_file():
                    with log.open(errors="replace") as stream:
                        stream.seek(self.session_offset)
                        output = stream.read()
                        self.session_offset = stream.tell()
                    if output:
                        self.append_log(output.rstrip())
            except OSError:
                # A missing log is not a success and does not end a running bridge.
                pass
            status = self.session_dir / "result.json"
            try:
                code = json.loads(status.read_text())["code"]
                if type(code) is not int:
                    raise ValueError('Invalid result code')
            except (OSError, ValueError, KeyError, TypeError):
                # The bridge can outlive a closed Terminal while APT finishes.
                # Never offer a second installation while that bridge is still running.
                import importlib.util
                bridge_spec = importlib.util.spec_from_file_location('mighty_nvidia_session_state', Path(__file__).with_name('session.py'))
                bridge = importlib.util.module_from_spec(bridge_spec)
                bridge_spec.loader.exec_module(bridge)
                if self.terminal_process.poll() is None or bridge.bridge_alive(self.session_dir):
                    return True
                if time.monotonic() - self.session_started < 3:
                    return True
                code = 1
            self.busy = False
            self.check.set_sensitive(True)
            self.exit.set_sensitive(True)
            # Require detection again before another installation attempt.
            self.install.set_sensitive(False)
            if code == 0:
                self.heading.set_text(T('Packages installed — restart needed'))
                self.message.set_text(T('The package and DKMS checks passed. Restart when convenient, then verify the driver is active. No restart was requested automatically.'))
            elif code in (20, 21):
                self.heading.set_text(T('Packages installed — Secure Boot step pending'))
                self.message.set_text(T('Complete Enroll MOK after restarting.') if code == 20 else
                                      T('The DKMS signing key still needs enrollment. Review the instructions in Terminal before restarting. Driver readiness is not verified.'))
                self.expander.set_expanded(True)
            else:
                self.heading.set_text(T('Installation did not complete'))
                self.message.set_text(T('Authentication may have been cancelled or APT/DKMS reported a problem. Some packages may have changed. Preserve the details; do not force-remove APT locks.'))
                self.expander.set_expanded(True)
            self.progress.set_text(T('Restart and verify') if code == 0 else T('Review details'))
            self.progress.set_fraction(0)
            return False

        def finish_demo(self):
            self.busy = False
            self.check.set_sensitive(True)
            self.exit.set_sensitive(True)
            failed = options.demo == "error"
            self.heading.set_text(T('Simulated installation failed') if failed else T('Preview finished'))
            self.message.set_text(T('This is a simulated error. No changes were made.') if failed else
                                  T('No driver was installed. This preview does not require a restart.'))
            self.progress.set_text(T('Simulated error') if failed else T('Simulation complete'))
            if failed:
                self.expander.set_expanded(True)
            return False

    class DriverApp(Adw.Application):
        def __init__(self):
            super().__init__(application_id="org.mighty.NvidiaDrivers.Preview",
                             flags=Gio.ApplicationFlags.NON_UNIQUE)

        def do_activate(self):
            self.window = DriverWindow(self)
            self.window.present()
            if options.smoke_test:
                GLib.timeout_add(200, self.exercise)

        def exercise(self):
            # Automated native UI check: controls and asynchronous output, no installs.
            w = self.window
            if w.result is None and not w.busy:
                w.check_gpu()
            elif w.result is not None and not w.busy:
                if w.result.package and not w.progress.get_visible():
                    w.expander.set_expanded(True)
                    w.install_demo()
                    # Folding details must not stop the running job.
                    w.expander.set_expanded(False)
                    GLib.timeout_add(700, lambda: w.expander.set_expanded(True))
                else:
                    failed = options.demo == "error"
                    assert not w.install.get_sensitive()
                    assert not w.busy and w.exit.get_sensitive()
                    if w.result.package:
                        text = w.buffer.get_text(w.buffer.get_start_iter(),
                                                 w.buffer.get_end_iter(), False)
                        assert "SIMULATION" in text or "SIMULATED ERROR" in text
                        w.expander.set_expanded(True)
                    print(json.dumps({"ui_smoke": "PASS", "scenario": options.demo,
                                      "detection": w.result.state,
                                      "details_expanded": w.expander.get_expanded(),
                                      "simulated_error": failed}), flush=True)
                    self.quit()
                    return False
            return True

    app = DriverApp()
    return app.run([sys.argv[0]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detect-json", action="store_true", help="Read-only hardware detection")
    parser.add_argument("--demo", choices=["detected", "no-gpu", "unsupported", "error"],
                        help="Preview with simulated hardware; never installs drivers")
    parser.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--language", choices=["en", "es"])
    options = parser.parse_args()
    global LANGUAGE
    if options.language: LANGUAGE = options.language
    if options.smoke_test and not options.demo:
        parser.error("--smoke-test requires --demo")
    if options.detect_json:
        print(json.dumps(asdict(demo_detection(options.demo) if options.demo else detect()), indent=2))
        return 0
    try:
        return run_gui(options)
    except (ImportError, ValueError, RuntimeError) as exc:
        print(f"GTK4/libadwaita are required for the window: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
