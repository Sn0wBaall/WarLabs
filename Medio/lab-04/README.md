# WarLabs - Lab 04 Atlas

### Nivel

**Medio**

### Descripción

Un portal de partes de mantenimiento permite consultar registros de una instalación. La búsqueda y los permisos de una tarea automatizada esconden una cadena de acceso hasta root.

### Objetivo

Enumera el portal, consigue acceso al sistema y escala privilegios para leer la flag en `/root/flag.txt`.

### Puesta en marcha

Desde la raíz del proyecto, con Docker disponible:

```bash
python3 warlabs_cli.py start lab-04
python3 warlabs_cli.py info lab-04
```

La web se publica en el puerto **8084** y SSH en el **2224** del anfitrión. También puedes lanzarlo desde la GUI. Los servicios son vulnerables por diseño y se publican en todas las interfaces: ejecútalo solo en una red aislada o de confianza.

### Pistas

1. No todas las consultas devuelven únicamente los registros que esperabas.
2. Las cuentas usadas para administrar el portal y el sistema pueden estar relacionadas.
3. Tras entrar, examina las tareas periódicas y quién puede modificar lo que ejecutan.

### Entregar la flag

```bash
python3 warlabs_cli.py solve lab-04
python3 warlabs_cli.py stop lab-04
```

`check lab-04` solo diagnostica si la flag existe dentro del contenedor; no registra el progreso.

### Aprendizajes

- Enumeración web e inyección SQL en una búsqueda.
- Extracción de datos de otra tabla y reutilización de credenciales en SSH.
- Revisión de permisos de ficheros ejecutados por cron y escalada de privilegios.
