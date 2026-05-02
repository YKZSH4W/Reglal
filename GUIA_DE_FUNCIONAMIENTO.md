# Cómo funciona el sistema

## 1. Inicio
Al abrir la app, primero aparece una **pantalla de bienvenida** con:

- nombre del proyecto;
- propósito del detector;
- lenguajes soportados;
- ventajas del mini‑lenguaje **ReglaL**;
- botón **Comenzar a Programar**.

## 2. Editor principal
La ventana principal está dividida en 4 zonas:

### Panel superior
Incluye:

- selector de lenguaje;
- **Ejecutar**;
- **Reglas** (abre el editor visual de reglas ReglaL);
- **Configuración**;
- **Guardar**;
- **Inicio**.

### Panel izquierdo
Es el **explorador / historial** de archivos.

Permite:

- abrir archivos de ejemplo;
- crear uno nuevo;
- ver su lenguaje y número de líneas.

### Panel central
Es el **editor de código**.

Incluye:

- numeración de líneas;
- posición actual de cursor;
- análisis automático al escribir;
- archivo activo.

### Panel derecho
Muestra los **problemas detectados**.

Incluye:

- conteo por severidad;
- filtros por severidad y regla;
- exportación del resumen actual;
- acceso al reporte final.

## 3. Modos de uso
### Modo principiante
Las incidencias muestran:

- mensaje;
- explicación;
- sugerencia.

### Modo avanzado
Las incidencias se muestran más compactas, priorizando:

- línea;
- columna;
- regla;
- mensaje técnico.

## 4. Motor de análisis
El sistema combina dos tipos de análisis:

### Reglas declaradas en ReglaL
ReglaL es un **DSL propio** (no JSON). Cada regla tiene:

- nombre;
- lenguaje;
- severidad (`error`, `warning`, `info`);
- patrón regex;
- mensaje.

Las reglas pueden definirse:

- escribiéndolas a mano en `reglas.rgl` desde el editor del IDE; o
- usando el **botón Reglas** del panel superior, que abre un editor visual con formulario CRUD (crear, editar, eliminar) y validación en vivo del regex y los campos.

### Heurísticas base
Además del ReglaL, el sistema detecta cosas como:

- líneas demasiado largas;
- tabs;
- indentación no múltiplo de 4;
- nombres genéricos (`foo`, `tmp`, `data`);
- `TODO` o `FIXME`;
- `eval`, `console.log`, `print`, `global`, `except:`, `using namespace std`, `goto`, `new`, etc.

## 5. Reporte final
El reporte del proyecto agrega:

- conteo por severidad;
- top de reglas recurrentes;
- archivos con más incidencias;
- observaciones de estructura básica;
- plan de mejora.

## 6. Guardado
Cuando presionas **Guardar**:

- se actualiza `workspace/session.json`;
- se guarda cada archivo visible dentro de `workspace/`;
- si `reglas.rgl` tiene errores, el guardado se bloquea.
