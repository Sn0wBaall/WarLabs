# WarLabs - Lab 03 LFI

### Nivel

**Fácil**

### Descripción

Laboratorio diseñado para practicar la identificación y explotación de una vulnerabilidad de **Local File Inclusion (LFI)** en una aplicación web, que permite la lectura de archivos internos del sistema.

Una vez obtenido el acceso al sistema, el laboratorio introduce una **mala configuración de permisos sudo** en el binario de `tar`, lo que permite una escalada de privilegios a root.

### Objetivo

Obtener acceso al sistema mediante las **credenciales filtradas** a través del LFI y posteriormente escalar privilegios a root para leer la flag en `/root/flag.txt`.

### Puesta en marcha

Necesitas Docker en funcionamiento y acceso a su demonio. Desde la raíz de WarLabs:

```bash
python3 warlabs_cli.py start lab-03
```

También puedes seleccionarlo en la interfaz gráfica y pulsar **Lanzar**. El laboratorio publica HTTP en el puerto **80** y SSH en el **22** del equipo anfitrión. Abre `http://localhost` si trabajas en ese equipo; desde otro, utiliza la dirección que muestra WarLabs.

Estos puertos también los usan otros laboratorios: detén el anterior antes de iniciar este. Los servicios son intencionadamente vulnerables y se publican en las interfaces de red; úsalos únicamente en una red de confianza o aislada.

### Entregar la flag

Cuando encuentres la flag, pulsa **Entregar flag** en la interfaz gráfica o ejecuta desde tu equipo:

```bash
python3 warlabs_cli.py solve lab-03
```

Introduce la flag cuando se solicite. El progreso queda guardado localmente. `check` es una herramienta de diagnóstico: comprueba el contenedor, pero no registra que hayas resuelto el reto.

### Detener el laboratorio

```bash
python3 warlabs_cli.py stop lab-03
```

También puedes pulsar **Detener** en la interfaz gráfica. Esto elimina el contenedor; no borra el progreso guardado.

### Aprendizajes

- Identificación de vulnerabilidades de **Local File Inclusion (LFI)** en aplicaciones web.
- Lectura de archivos sensibles del sistema mediante **LFI**.
- Filtración de **credenciales** a través de archivos internos.
- Acceso al sistema mediante **SSH**.
- Enumeración de binarios con permisos especiales en Linux.
- Escalada de privilegios mediante una **mala configuración de permisos sudo**.
