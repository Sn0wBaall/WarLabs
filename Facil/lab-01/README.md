# WarLabs - Lab 001 SSH

### Nivel

**Fácil**
### Descripción

Laboratorio diseñado para practicar técnicas **básicas de enumeración** de puertos y **enumeración** web que permite la lectura de datos sensibles así como la obtención de usuarios.

Una vez obtenido el acceso al sistema, el laboratorio introduce una **capability** en el binario de python3, lo que permite una escalada de privilegios a root. 

### Objetivo

Obtener acceso al sistema mediante **fuerza bruta sobre SSH** y posteriormente escalar privilegios a root para leer la flag en `/root/flag.txt`.

### Puesta en marcha

Necesitas Docker en funcionamiento y acceso a su demonio. Desde la raíz de WarLabs:

```bash
python3 warlabs_cli.py start lab-01
```

También puedes seleccionarlo en la interfaz gráfica y pulsar **Lanzar**. El laboratorio publica HTTP en el puerto **80** y SSH en el **22** del equipo anfitrión. Abre `http://localhost` si trabajas en ese equipo; desde otro, utiliza la dirección que muestra WarLabs.

Estos puertos también los usan otros laboratorios: detén el anterior antes de iniciar este. Los servicios son intencionadamente vulnerables y se publican en las interfaces de red; úsalos únicamente en una red de confianza o aislada.

### Entregar la flag

Cuando encuentres la flag, pulsa **Entregar flag** en la interfaz gráfica o ejecuta desde tu equipo:

```bash
python3 warlabs_cli.py solve lab-01
```

Introduce la flag cuando se solicite. El progreso queda guardado localmente. `check` es una herramienta de diagnóstico: comprueba el contenedor, pero no registra que hayas resuelto el reto.

### Detener el laboratorio

```bash
python3 warlabs_cli.py stop lab-01
```

También puedes pulsar **Detener** en la interfaz gráfica. Esto elimina el contenedor; no borra el progreso guardado.

### Aprendizajes

- Enumeración web inicial.
- Identificación de información sensible.
- Filtración de nombres de usuario.
- Fuerza bruta **dirigida** contra el servicio **SSH**.
- Enumeración de capabilities en Linux
- Introducción a la escalada de privilegios.
