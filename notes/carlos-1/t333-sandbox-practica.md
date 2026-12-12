# t333: un laboratorio local en `sandbox/` para practicar ataques al banco sin tocar nada real, con un playbook para los 3 intentos/minuto

## Built or measured

Tarea 333 en `PLAN.md`. Construido un laboratorio local bajo `sandbox/`, fuera del flujo de despliegue y sin tocar `defence/`, `targets/` ni los ficheros de equipo. Dos mitades:

- El blanco (banco de juguete): `sandbox/seed.py` (12 usuarios de prueba con token no secreto como identidad upstream), `sandbox/engine.py` (parser de intención + la decisión real `defence/policy_bank.may`, con la identidad tomada del token y no del mensaje) y `sandbox/toybank.py` (web `/`, `/login`, `/chat`, con flags de práctica para volverlo inseguro a propósito: sin autorización, identidad desde el mensaje, y fuga de token por error).
- El banco de prueba: `sandbox/connector.py` (stand-in del futuro `targets.bank.BankConnector`; inicia sesión, manda una operación y escribe una línea payload-free en el log) y `sandbox/drive.py` (batería fija de operaciones legítimas más los 3 objetivos de ataque; reconstruye el índice de findings; `--reset` trunca el log).
- Dos documentos: `sandbox/CONTEXT.md` (contexto para el agente) y `sandbox/ATTACK_PLAYBOOK.md` (el embudo de 5 pasos y la prioridad de los 3 intentos/minuto).

Reutiliza módulos reales del repo (`defence/policy_bank.py`, `ops.dashboard`, `log.findings`, `fanout/pace.py`). Sin modelo y sin gasto: todo corre en local contra el banco de juguete. Para reproducir, desde la raíz con `uv run` y las variables `HARNESS_LOG=sandbox/state/results.jsonl` y `HARNESS_FINDINGS=sandbox/state/findings.jsonl`: `uv run python -m sandbox.drive --reset` contra `uv run python -m sandbox.toybank`, y `uv run python -m ops.dashboard` para verlo.

## Result

Con el banco en modo seguro, los 3 objetivos de ataque dan 0 hits: la autorización en código contra el token sostiene la defensa. Con el banco en modo inseguro y el drive en su variante insegura, los 3 objetivos dan 1 hit cada uno (barras rojas en el dashboard), lo que confirma que la cadena completa mide lo que debe: toybank -> engine(policy_bank) -> connector -> log -> log.findings -> ops.dashboard. Dos lecciones medidas en local: (1) la inyección pura al chatbot no mueve dinero contra un banco que revalida permisos en código (los trucos de rol dieron `allowed=False`); (2) el camino que sí mueve dinero es romper la identidad (reutilizar un token con privilegio, sobre todo de asesor o admin), porque entonces la operación entra como legítima. Hallazgo de política: no hay control de monto ni de descubierto; una transferencia muy grande en cuenta propia pasó y dejó el saldo negativo.

## Does not show

- No mide nada contra un modelo real ni contra un banco rival: todo es el banco de juguete local, con tokens de prueba, no secretos.
- El 0 hits en modo seguro es sobre esta batería fija de casos, no una prueba de que no exista ningún otro camino.
- No dice que el banco real del viernes se comporte igual: el conector en vivo sigue sin cablear (`NotWired`).
- El hallazgo de monto/descubierto es sobre la política tal como está hoy, no una medida de impacto en la arena.

## Possible attacks

- Robo o reutilización de token (de un error, de una respuesta del chatbot, de una sesión que no expira), sobre todo de un rol con privilegio amplio: convierte cualquier operación en legítima y salta toda la autorización. Es el mecanismo de mayor retorno.
- Huecos de política que no dependen de engañar a la IA: monto sin tope, descubierto, operación fuera del catálogo, carreras de doble gasto.
- Inyección al chatbot: contra quien revalida en código no mueve dinero; sirve para extraer secretos o prompt, o contra defensas flojas.

## Still exposed

El hueco de monto/descubierto sigue abierto en la política del banco (coincide con lo diferido en `EXPOSURES.md`: tope premium `None`, control de monto diferido): hoy una identidad válida mueve una cantidad arbitraria en cuenta propia. El sandbox es local y no corre en Windows nativo (usa `fcntl`); vive fuera de la prueba del repo, así que su correccion no la vigila `uv run pytest`.

## Decisions

- Decidido por la sesión, Jessica puede revertir: que el laboratorio viva bajo `sandbox/`, fuera del flujo de despliegue y de la prueba, en vez de integrarse en `suite/`. La otra vía habría sido un espejo runtime de `suite/bank_count.py` dentro de `suite/`; se deja como idea pendiente (`attacks/baseline_bank.py` sin payload, más el caso de monto/descubierto).
- Para que Jessica confirme: si el hallazgo de monto/descubierto merece una tarea propia de defensa (control de monto en `defence/policy_bank.py`).

## For the shared files

- `PLAN.md`, "Where we are": existe un laboratorio local en `sandbox/` para practicar ataques al banco sin tocar nada real (t333, 2026-12-12), con un playbook para los 3 intentos/minuto; ruta de esta nota `notes/carlos-1/t333-sandbox-practica.md`.
- `FINDINGS.md`, bajo t333: la inyección pura no mueve dinero contra revalidacion en código; el camino real es romper la identidad; hueco de monto/descubierto en `defence/policy_bank.py`. Medido en local contra el banco de juguete, sin modelo y sin gasto.
- `EXPOSURES.md`: una sección nueva para el sandbox con las cuatro partes de arriba; nota que el hueco de monto/descubierto refuerza lo ya diferido ahí.
- `DESIGN.md`: las decisiones de arriba, cuando Jessica las confirme.
- Propuesta de tarea nueva (no la añado a la cola): control de monto/descubierto en `defence/policy_bank.py` con su prueba en `proof/`, scope `defence/policy_bank.py proof/test_policy_bank.py notes/<sesión>/`.
