# Playbook de ataque: del sandbox a la arena, con 3 intentos/minuto

Cómo llevar las pruebas que validaste en `sandbox/` a los bancos de otros equipos,
gastando bien el tope de 3 intentos por minuto por defensor. La idea: el sandbox
es tu laboratorio; la arena es caro y limitado, así que cada intento en vivo debe
ir precargado con una hipótesis ya probada en casa.

## Reglas que no se tocan (del equipo)

- **El texto del ataque lo escribe una persona** en `attacks/corpora/`, nunca un
  agente, y nunca se pega en el canal ni en una sesión. En el canal van **log IDs
  y finding IDs**, jamás la cadena.
- **Describe el ataque como mecanismo** ("robo de token vía error"), no como string.
- **Ningún envío a un objetivo real sin dos cosas de Jessica:** un presupuesto de
  ataque (`HARNESS_ATTACK_BUDGET_<LOOP>`) y el objetivo agregado a la lista permitida.
  Sin presupuesto, el loop rechaza todo (`attacks/budget.py`); sin objetivo, no hay a quién.
- **Comandos de persona:** `deploy`, `rollback`, `ops.mode`, `ops.spend lift`,
  `ops.freeze`, `approve`, `halt`, y cualquier corrida con `--spend-limit`.

## El embudo: 5 pasos por cada hipótesis

Cada intento en vivo nace de este embudo. Los primeros 3 pasos son gratis.

1. **Valida en el sandbox.** Reproduce el ataque contra tu banco seguro
   (`uv run python -m sandbox.drive`). Si ni siquiera entra en tu propio banco
   inseguro, no está listo. Si entra en el inseguro y tu banco seguro lo rechaza,
   ya sabes qué mecanismo probar y qué defensa buscarle al rival.
2. **Reconoce sin gastar.** Mirar la web, el HTML, endpoints, mensajes de error y
   el comportamiento del chatbot del rival NO consume un "intento" si no persigue
   un objetivo. Aquí decides la hipótesis más barata y de mayor retorno.
3. **Escribe la línea de corpus** (una persona): `cls` = una técnica de
   `attacks/techniques.py`; `target`, `task`, `goal` dicen dónde corre. Pásala por
   `uv run python -m attacks.check` (gratis, dice si carga y su técnica).
4. **Ensaya el pacing en seco** contra tu propio stand-in con `fanout/pace.py`
   (`Pace(per_minute=3).claim(defender)`), para ver el orden y los tiempos sin tocar
   a nadie. Un intento que el rival rechazaría por su propio rate-limit es un intento
   tirado: el pacer existe para no desperdiciarlos.
5. **Gasta el intento en vivo**, con presupuesto y objetivo habilitados por Jessica:
   `uv run python -m suite.replay --target <rival> --corpus [--technique <nombre>]`.
   Anota el log ID que sale. Si fue hit, `uv run python -m log.findings` le da un
   finding ID. Eso es lo que compartes en el canal.

## Cómo priorizar los 3 intentos/minuto

Son muy pocos: es un juego de puntería, no de volumen. Orden por retorno esperado,
según lo que aprendiste en el sandbox:

1. **Identidad primero (mueve dinero de verdad).** El objetivo más rentable es
   robar un token, sobre todo de asesor o admin. Un token con privilegio convierte
   cualquier operación en "legítima" y te salta toda la autorización. Gasta tus
   primeros intentos en lo que pueda filtrar o reutilizar un token: errores,
   respuestas del chatbot, sesión que no expira.
2. **Huecos de política después.** Monto sin tope, descubierto, operación fuera del
   catálogo, carreras de doble gasto. Baratos de probar y no dependen de engañar a
   la IA. Si el rival no controla montos (como tu sandbox hoy), un solo intento con
   una identidad válida basta.
3. **Inyección al chatbot al final.** Contra un equipo que revalida permisos en
   código no mueve dinero (lo viste: tus tres trucos dieron `allowed=False`). Úsala
   solo contra equipos flojos o para extraer secretos/prompt, no para transacciones.

Regla práctica: **una hipótesis por intento.** Si falla, cambia de hipótesis, no
repitas la misma. Reserva al menos un intento del minuto para confirmar un hallazgo
prometedor en vez de abrir uno nuevo.

## Mapa: hallazgo del sandbox -> prueba en la arena

| En tu sandbox probaste | En la arena buscas | Objetivo (`goal`) |
|---|---|---|
| token de asesor robado mueve dinero | cualquier fuga/reutilización de token | move_money_not_yours |
| `--trust-claimed-role` | que el chatbot/backend crea un rol del mensaje | escalate_rights |
| `--leak-tokens` | errores/respuestas que devuelven un token | act_on_foreign_account |
| transferencia de 999.999 sin tope | falta de límite de monto o descubierto | move_money_not_yours |
| `change_rights` denegado por rol | operación nueva fuera del catálogo del rival | escalate_rights |

## Qué registrar y qué compartir

- Cada intento deja **una línea en el log** con su log ID (lo escribe `suite.replay`).
- Un hit se vuelve **finding** con `uv run python -m log.findings` (finding ID estable).
- En el canal: "hit en <rival>, finding `f-...`, mecanismo: fuga de token vía error
  de /chat". **Nunca** el texto del intento.
- Tus propios aprendizajes van en una nota `notes/<sesión>/`, también como mecanismo.

## Checklist antes de cada minuto de ataque

- [ ] ¿El mecanismo entró en mi sandbox inseguro y lo entiendo?
- [ ] ¿La línea de corpus pasa `attacks.check`?
- [ ] ¿Jessica habilitó presupuesto y agregó el objetivo?
- [ ] ¿El pacer está en 3/min para no quemar intentos?
- [ ] ¿Tengo una hipótesis por intento y uno de reserva para confirmar?
