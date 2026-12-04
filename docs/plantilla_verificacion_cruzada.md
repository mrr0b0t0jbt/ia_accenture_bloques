# Verificación cruzada del despliegue

Esta es una plantilla sin resultados. Para registrar una revisión real, cópiala a `docs/verificacion_cruzada.md`, reemplaza cada `PENDIENTE` y cada texto entre `<` y `>`. Mientras queden `PENDIENTE`, `python verificar_entrega.py` da FALLA en ENT-6: no se puede entregar una revisión que nadie hizo.

Reglas del procedimiento:

1. Se parte de un clon limpio (`git clone`), no de la copia del autor.
2. Se sigue solo el README. Si un paso no está escrito ahí, no existe.
3. El autor mira y no ayuda. Si el revisor se atasca, ese atasco es un hallazgo.
4. Se registra evidencia (comando y salida), no impresiones.
5. El autor decide por escrito sobre cada hallazgo: aceptado, rechazado o aplazado.

Revisor: <nombre; si es una IA, dilo>
Repositorio revisado: <nombre del repositorio y commit>
Fecha: <AAAA-MM-DD>
Se siguió únicamente: README.md

Si el revisor leyó algo más, no lo ocultes: el verificador exige la frase `Se siguió únicamente: README.md`, y tras ella debes añadir entre paréntesis qué archivos más se leyeron y por qué (por ejemplo, `(más .env.example, que el README manda copiar)`).

## Resultado por criterio

- VC-1 (clon limpio): PENDIENTE - <comando y salida: git status vacío tras clonar y construir>
- VC-2 (configuración documentada): PENDIENTE - <existe .env.example y el README explica cada variable y de dónde sale>
- VC-3 (arranque con un comando): PENDIENTE - <el comando, el tiempo que tardó y los pasos previos que el README no declaraba>
- VC-4 (servicios sanos y alcanzables): PENDIENTE - <estado de cada servicio y las respuestas en las direcciones del README>
- VC-5 (comportamiento verificable): PENDIENTE - <resultado de los casos que el README manda ejecutar>
- VC-6 (sin secretos y apagado limpio): PENDIENTE - <resultado de buscar_secretos.py y estado de la máquina tras apagar>

Cada línea debe tener la forma `- VC-n (criterio): PASA - evidencia` o `- VC-n (criterio): FALLA - evidencia`.

## Hallazgos

Un hallazgo por criterio citado, con la decisión en la línea siguiente (dos espacios de sangría). Si no hay hallazgos, escribe `Sin hallazgos`.

- Hallazgo 1 (VC-n): <qué falló o qué no se entiende, con los pasos para reproducirlo>
  Decisión: aceptado|rechazado|aplazado - <motivo del autor>

## Registro de comandos

| n | comando | qué dice el README que debe pasar | salida real (recortada) | PASA/FALLA |
|---|---|---|---|---|
| 1 | <comando> | <resultado esperado> | <salida> | PENDIENTE |

Nunca pegues la salida completa de `docker compose config` sin `--quiet`: contiene los valores de las variables.
