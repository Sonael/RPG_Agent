[Documentação](../README.md)

# Limitações conhecidas

Documentadas honestamente, coisas que sei que poderiam estar melhores:

- **A ação de uma habilidade caseira sai do nome.** A magia do SRD e a
  característica de classe dizem o próprio custo (`_slot_da_habilidade`); uma
  técnica inventada que seja ação bônus só é reconhecida se o nome lembrar uma
  das conhecidas (`_ABILITY_BONUS_PATTERNS`). Sem isso, custa a Ação.
- **Item inventado só faz o que a descrição diz.** O motor lê dela o dado da
  arma e o efeito do consumível (`rpg/itens_proprios.py`). Sem descrição, a
  arma vale pelo nome ("Katana" é uma espada longa) e o consumível fica
  travado na tela, com o motivo. Bomba inventada acerta um alvo, não a zona.
- **A regra de uma magia por turno vale na tela tática.** É lá que existe a
  economia do turno; `use_ability` chamado pelo Mestre, fora dela, não a
  confere.
- **Tipo de dano em magia depende da descrição.** Ataques com arma e stat
  blocks de monstro têm o tipo resolvido com segurança; magias da ficha são
  lidas do texto ("3d6 dano de fogo"). Uma habilidade caseira com descrição
  vaga sai sem tipo — e dano sem tipo não sofre modificador nenhum, que é o
  comportamento seguro, mas silencioso. Fix futuro: campo `tipo_dano`
  explícito em `learn_ability`.
- **Teste de concentração é rolado pelo sistema**, inclusive para
  personagens jogáveis, ao contrário dos testes de perícia e de morte. O
  gatilho acontece no meio do turno do inimigo, e parar para pedir um d20
  quebraria o fluxo. O resultado é sempre mostrado.
- **Prata/adamante são detectados pelo NOME do item.** "espada prateada"
  fura a imunidade do lobisomem; "espada longa (revestida em prata)" não.
  Enquanto o inventário não tiver campo de material, é heurística de texto.
- **Característica que depende da cena é do Mestre.** As de efeito numérico
  têm regra no motor: crítico ampliado, Golpe Divino, estilos, ki, manobras
  (`rpg/superioridade.py`), reações (`rpg/reacoes.py`) e as ações de classe e
  de arquétipo (`rpg/resolucao.py`, `rpg/subclasses.py`). As outras aparecem no
  cartão com o selo "o Mestre decide".
- **Zonas no lugar de metros.** Uma zona tem uns 9 metros, e o que é menor que
  isso some: os 3 metros a menos do Raio de Gelo, a luz de 6 metros. O tamanho da
  criatura também não existe no combate, e por isso o Matador de Gigantes não
  entrou nas técnicas do caçador.
- **Magias simplificadas.** Bola de Fogo Controlável explode na hora; da Tempestade
  da Vingança só sai o primeiro efeito; Rogar Maldição tem um modo só; Comando
  custa o turno do alvo, qualquer que seja a palavra; Esquentar Metal não confere
  se o alvo usa metal; o Granizo não testa a concentração de quem está dentro.
- **Itens que ficaram com o Mestre.** Guardar magia (Anel de Armazenar Magia, Cetro
  da Absorção), devolver magia (Anel de Reflexão), quebrar o Cajado do Poder e
  puxar para si a flecha do vizinho não têm regra no motor. A lista inteira, com o
  que cada item faz, está em [Itens, um a um](../regras/itens-um-a-um.md).
- **Mente Dividida e Pedra Transmutadora** não têm regra no motor: a concentração
  é uma só.
- **Tokens em `localStorage`**, o XSS está mitigado (sanitização DOMPurify),
  mas a migração do refresh token para cookie `httpOnly` é um item pendente
  de endurecimento.
- **`main.py` (CLI)** foi removido, o sistema só roda via servidor web.
- **Multimodal**: a IA hoje só lê/escreve texto (sem imagens).
- **Sessão na memória do processo** (`_ACTIVE_BY_USER`, em `rpg/memory.py`):
  se o servidor reinicia, quem estava jogando reabre a campanha pelo menu. Nada
  se perde, porque cada turno termina gravado.
