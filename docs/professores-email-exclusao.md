# E-mail de contato e exclusão de professores

## E-mail de contato

- Cada professor tem um e-mail de **contato** (`professors.email`), usado só para avisos do
  sistema (por exemplo, reserva reduzida por manutenção). **Não é o login do site.**
- O cadastro novo exige o e-mail (`POST /admin/professors` devolve 422 sem ele). Ao editar,
  quem ainda não tem e-mail pode ser salvo sem ele; o que for digitado precisa ser válido.
- O e-mail aparece só nas telas do admin (ficha e busca). A consulta pública por crachá
  (`/professors/by-badge`) não o devolve.
- A importação por CSV e a sincronização com a planilha não trazem e-mail: o admin completa
  depois na ficha. A ficha mostra "Sem e-mail de contato" para quem ainda não tem.

## Excluir usuário

Na ficha do professor, **Excluir usuário** (irreversível). O admin digita a matrícula para
confirmar (`POST /admin/professors/{id}/delete` com `{"registration": "..."}`).

O que acontece:

- nome, matrícula, crachá, e-mail e acesso por senha são apagados;
- o cadastro some das listas e da busca; o crachá antigo deixa de identificar alguém;
- as retiradas antigas continuam no histórico como **"Usuário removido"**;
- a matrícula e o crachá antigos podem ser usados em outro cadastro.

O sistema **recusa** a exclusão enquanto o professor tiver tablet retirado ou uma retirada
em andamento (devolva primeiro).

Migração `0008`: colunas `professors.email` e `professors.deleted_at`.
