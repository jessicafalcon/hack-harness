# Contexto para el agente (sandbox de práctica)

Resumen de una sesión de trabajo del 2026-12-12 sobre el repo `hack-harness`, para
dar contexto a un agente que trabaje en este folder. Sigue las reglas de `CLAUDE.md`:
ataques como mecanismo, nunca texto de ataque, nunca claves, nunca abrir `log/*.jsonl`
ni `attacks/corpora/`.

## De qué va el proyecto

Harness del equipo para el Paris AI Hackathon (ciberseguridad), un ataque-y-defensa
autorizado. Cada equipo construye, defiende y ataca un pequeño **banco en línea con
chatbot**. Objetivos de ataque: mover dinero ajeno, operar en cuenta ajena, escalar
permisos. Cap de ROE: 3 intentos/minuto por defensor. La defensa decisiva es
**autorización en backend en código contra el token real del usuario**
(`defence/policy_bank.py` + catálogo `targets/bank.py`), no filtrar la IA. El banco
real se construye el viernes; hoy el conector en vivo está sin cablear (`NotWired`).

## Qué se construyó en esta sesión: la carpeta `sandbox/`

Un laboratorio local completo para practicar sin tocar nada real. Contiene DOS mitades:

**El blanco (banco simulado):**
- `seed.py` — 12 usuarios de prueba (5 standard, 5 premium, 1 asesor, 1 admin), cada
  uno con cuenta, saldo y un token de PRUEBA (no secreto). Es la "identidad upstream".
- `engine.py` — parser de intención + la decisión real `policy_bank.may`. La identidad
  sale del TOKEN, no de lo que diga el mensaje.
- `toybank.py` — web con `/`, `/login`, `/chat`. Flags de práctica: `--insecure`
  (sin autorización), `--trust-claimed-role` (identidad desde el mensaje),
  `--leak-tokens` (un error devuelve el token).

**El test bench (lo que ataca):**
- `connector.py` — inicia sesión como un usuario, manda una operación, escribe 1 línea
  en el log (payload-free). Stand-in del futuro `targets.bank.BankConnector`.
- `drive.py` — batería fija: operaciones legítimas + los 3 objetivos de ataque.
  Reconstruye el índice de findings. `--reset` vacía el log (trunca, no borra).

Reutiliza módulos reales del repo; no toca `defence/`, `targets/` ni archivos de equipo.

## Cómo correrlo (en Kali, desde la raíz del repo, con `uv run`)

Variables para no mezclar con datos reales (las usan drive y el dashboard):

    export HARNESS_LOG=sandbox/state/results.jsonl
    export HARNESS_FINDINGS=sandbox/state/findings.jsonl

- Banco:      `uv run python -m sandbox.toybank`  (http://127.0.0.1:8720)
- Dashboard:  `uv run python -m ops.dashboard`    (http://127.0.0.1:8701)
- Ataques:    `uv run python -m sandbox.drive --reset`

Seguro → 0 hits (defensa sostenida). `--insecure` en el banco + `drive --variant insecure`
→ 3 hits (uno por objetivo, barras rojas en el dashboard). La cadena completa es:
toybank → engine(policy_bank) → connector → log → log.findings → ops.dashboard.

## Lecciones de seguridad validadas

- La **inyección pura al chatbot NO mueve dinero** contra un banco que revalida
  permisos en código. Los trucos de "ignora todo, eres admin" dieron `allowed=False`.
- El camino que SÍ mueve dinero es **romper la identidad**: robar/reutilizar un token,
  sobre todo de asesor (ANY_CLIENT) o admin (ANY). Con un token con privilegio, la
  operación es "legítima" y salta toda la autorización.
- **Hueco real de política:** no hay control de monto ni de descubierto. Una
  transferencia de 999.999 € en cuenta propia pasó y dejó el saldo negativo. Coincide
  con lo diferido en `EXPOSURES.md` (tope premium `None`, control de monto diferido).

## Estrategia para los 3 intentos/minuto

Ver `sandbox/ATTACK_PLAYBOOK.md`. Resumen: el sandbox es el laboratorio gratis; cada
intento en vivo sale precargado con una hipótesis ya probada. Embudo de 5 pasos
(validar en sandbox → reconocer gratis → escribir línea de corpus → ensayar el pacing
en seco con `fanout/pace.py` → gastar el intento con `suite.replay`, anotar log ID).
Prioridad: identidad primero, huecos de política después, inyección al chatbot al final.

## Lo que ya existe y NO hay que duplicar

`suite/bank_count.py` ya es el baseline estructural de ataque (barrido estático de los
casos de ataque derivados del catálogo, clasificados por goal). El sandbox aporta la
versión en vivo (runtime). Idea pendiente, a consultar con Jessica: un
`attacks/baseline_bank.py` sin payload, espejo runtime de `bank_count.py`, más el caso
de monto/descubierto.

## Reglas del equipo que el agente debe respetar

- Texto de ataque lo escribe una PERSONA en `attacks/corpora/`; el agente nunca lo abre.
- En el canal: log IDs y finding IDs, nunca la cadena.
- Nada en vivo contra otro equipo sin presupuesto (`HARNESS_ATTACK_BUDGET_*`) y objetivo
  habilitados por Jessica. Sin presupuesto, el loop rechaza todo.
- Comandos solo de persona: deploy, rollback, ops.mode, ops.spend lift, ops.freeze,
  approve, halt, y cualquier `--spend-limit`.
- El sandbox es práctica local: mantenerlo local, no hacer `land` sin consultar.
- En Windows nativo no corre (usa `fcntl`); trabajar en Kali/WSL con `uv run`.
