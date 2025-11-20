# Release Notes: v1.33.0 to v1.34.0

**Repository:** getlago/lago
**Generated:** 2025-11-06 22:06 UTC

---

## Features

### Nueva función: MISTRAL_API_KEY

Ahora puedes almacenar y utilizar de forma segura tu clave de API de Mistral con el agente de IA.

*By: Romain Sempé*

### Nuevos conectores añadidos

Ahora puedes acceder a conectores adicionales para mejorar tu experiencia.

*By: Jérémy Denquin*


## Bug Fixes

### Fixed Docker Compose file issues

This update addresses connection issues with Redis, Redpanda, and Clickhouse when running 'lago up -d'.

*By: Yohan Robert*

### Corregidos los dependencias del contenedor de desarrollo para el procesador de eventos

Se actualizaron las dependencias del contenedor de desarrollo para usar versiones fijas de `air` y `dlv` y evitar fallos en la compilación.

*By: Yohan Robert*

### Problema solucionado con la construcción de la imagen de Docker

Los usuarios ahora experimentarán un rendimiento mejorado al construir una única imagen de Docker.

*By: Vincent Pochet*

### Corregido enlace roto de plantilla en el README

Ahora puedes acceder fácilmente a las plantillas desde el README sin encontrarte con un error 404.

*By: Sin-Woo Bang*


---

*Total changes: 6*

*Generated with Release Notes Automation*