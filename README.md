# Lenguaje IDE · versión Python

Aplicación de escritorio hecha con **Python + Tkinter** que adapta el diseño del proyecto **Lenguaje** a una interfaz local con estas partes:

- pantalla de bienvenida;
- editor principal;
- explorador e historial de archivos;
- panel derecho de problemas detectados;
- soporte para **JavaScript, Python, Java, C++, TypeScript y ReglaL**;
- modo **principiante** y **avanzado**;
- **reporte final** y exportación de resumen.

## Ejecutar

```bash
python main.py
```

## Estructura

- `main.py`: inicia la aplicación.
- `lenguaje_ide/reglal.py`: lexer, parser y compilador del mini‑lenguaje **ReglaL**.
- `lenguaje_ide/analyzer.py`: reglas base y heurísticas del detector.
- `lenguaje_ide/storage.py`: persistencia local de archivos, sesión y reportes.
- `lenguaje_ide/ui/`: paquete con la interfaz Tkinter (`theme`, `widgets`, `home`, `editor`, `dialogs`, `rules`, `app`).
- `workspace/`: se crea automáticamente para guardar la sesión.
- `reportes/`: carpeta sugerida para exportaciones.

## ReglaL

**ReglaL es un DSL propio** (no es JSON ni YAML). Usa una sintaxis declarativa por bloques `regla nombre { … }` con palabras clave fijas:

```txt
regla no-var {
  en: javascript, typescript
  severidad: warning
  patron: /\bvar\b/g
  mensaje: "Evita usar var. Usa let o const."
}
```

Cada regla define:

- nombre (letras, dígitos, `_` o `-`);
- lenguajes donde aplica (uno o varios separados por coma);
- severidad (`error`, `warning`, `info`);
- patrón regex (entre `/…/` con flags opcionales `g`, `i`, `m`, `s`, `x`);
- mensaje para el usuario (entre comillas).

Las reglas custom se guardan en `workspace/reglas.rgl` y pueden editarse:

- escribiendo el archivo directamente desde el editor del IDE; o
- usando el **editor visual de reglas** (botón **📐 Reglas** del header), que ofrece formulario CRUD con validación en vivo.

## Funciones principales del sistema

### Pantalla inicial
Resume el objetivo del proyecto, los lenguajes soportados y el enfoque UX/HCI.

### Editor principal
Incluye:

- barra superior con **Ejecutar**, **Configuración**, **Guardar** e **Inicio**;
- explorador de archivos a la izquierda;
- editor con numeración de líneas al centro;
- problemas detectados a la derecha;
- barra inferior de estado.

### Modo principiante
Muestra mensajes más explicativos y sugerencias concretas.

### Modo avanzado
Muestra incidencias compactas, filtrables y preparadas para exportación.

### Reporte final
Analiza todos los archivos del proyecto y genera:

- conteo por severidad;
- top de reglas recurrentes;
- archivos con más incidencias;
- revisión básica de estructura del proyecto;
- plan de mejora.

## Persistencia
Al guardar, la aplicación escribe:

- la sesión completa en `workspace/session.json`;
- una copia de cada archivo visible en `workspace/`.

## Requisitos

Solo requiere Python 3 con Tkinter disponible.
