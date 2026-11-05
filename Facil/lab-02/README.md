# WarLabs - Lab 02 PHP
### Nivel

**Fácil**

### Descripción

Laboratorio diseñado para practicar la identificación y explotación de una vulnerabilidad de **subida de archivos en una aplicación web**, que permite ejecución remota de comandos (**RCE - Remote Command Execution**).

Una vez obtenido el acceso al sistema, el laboratorio introduce una **mala configuración de permisos SUID** en el binario de PHP, lo que permite una escalada de privilegios a root.

### Objetivo

Obtener acceso al sistema mediante una **reverse shell** y posteriormente escalar privilegios a root para leer la flag en `/root/flag.txt`.

### Puesta en marcha

Necesitas Docker en funcionamiento y acceso a su demonio. Desde la raíz de WarLabs:

```bash
python3 warlabs_cli.py start lab-02
```

También puedes seleccionarlo en la interfaz gráfica y pulsar **Lanzar**. El laboratorio publica HTTP en el puerto **80** del equipo anfitrión. Abre `http://localhost` si trabajas en ese equipo; desde otro, utiliza la dirección que muestra WarLabs.

Este puerto también lo usan otros laboratorios: detén el anterior antes de iniciar este. El servicio es intencionadamente vulnerable y se publica en las interfaces de red; úsalo únicamente en una red de confianza o aislada.

### Entregar la flag

Cuando encuentres la flag, pulsa **Entregar flag** en la interfaz gráfica o ejecuta desde tu equipo:

```bash
python3 warlabs_cli.py solve lab-02
```

Introduce la flag cuando se solicite. El progreso queda guardado localmente. `check` es una herramienta de diagnóstico: comprueba el contenedor, pero no registra que hayas resuelto el reto.

### Detener el laboratorio

```bash
python3 warlabs_cli.py stop lab-02
```

También puedes pulsar **Detener** en la interfaz gráfica. Esto elimina el contenedor; no borra el progreso guardado.

### Aprendizajes

- Identificación de vulnerabilidades de **subida de archivos** en aplicaciones web.
- Ejecución remota de comandos (**RCE**) mediante archivos PHP.
- Obtención de acceso al sistema a través de **reverse shells**.
- Enumeración de binarios con permisos especiales en Linux.
- Escalada de privilegios mediante una **mala configuración de permisos SUID**.
