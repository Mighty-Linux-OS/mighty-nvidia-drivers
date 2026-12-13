# Mighty NVIDIA Drivers

[**Mighty Linux OS**](https://github.com/Mighty-Linux-OS) · Linux 4 everyone

Ayuda a detectar la GPU y revisar las opciones de controladores disponibles en Debian.

## Primeros pasos

Explorá la interfaz con un escenario simulado. Para ver las demás opciones, usá `--help`.

```sh
/usr/bin/python3 app/nvidia/mighty_nvidia.py --demo detected
```

La instalación requiere la integración de Mighty con APT y PolicyKit. Revisá las instrucciones de reinicio y Secure Boot antes de aplicar cambios. Un escenario simulado no confirma que el controlador funcione en tu equipo.

[Documentación técnica](app/nvidia/README.md) · [Código del asistente](app/nvidia/)

## Pruebas

Desde la raíz del proyecto, ejecutá `python3 -m unittest discover -s tests -v`.

## Licencia y responsabilidad

El [código propio](LICENSE) se distribuye bajo la [GPL versión 3 o posterior](COPYING). Los paquetes de controladores se obtienen de los repositorios del sistema y están sujetos a sus condiciones.

Mighty es una distribución personal. La instalación y el uso quedan bajo la exclusiva responsabilidad de quien utiliza el software. Se ofrece sin garantías. En la medida permitida por la legislación aplicable, los autores y colaboradores no responden por daños derivados de su uso. Consultá los apartados 15 a 17 de la licencia.
