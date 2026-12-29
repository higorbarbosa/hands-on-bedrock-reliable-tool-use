# Hands-on | Uso confiável de ferramentas com Amazon Bedrock Converse, AWS Lambda e DynamoDB

[English](README.md) · **OrderGuard** · AIP-C01 · Skill 2.1.6

Quem trabalha no atendimento de uma loja virtual ouve duas perguntas bem parecidas. “Meu pedido já saiu?” exige uma consulta. Já “Dá para cancelar antes de sair?” pode alterar o mesmo registro que a equipe de expedição está prestes a usar.

Com **tool use**, a aplicação informa ao modelo quais operações oferece e quais dados cada uma aceita. O modelo pode sugerir uma chamada. Cabe à aplicação decidir se vai executá-la e quais informações devolver ao modelo.

## Conhecendo o OrderGuard

O OrderGuard é um assistente de atendimento de uma loja fictícia. Você vai assumir o papel de atendente pelo console da Lambda. Um cliente quer cancelar a compra de um notebook, o pedido **1042**, antes do envio. Outro pedido, o **1043**, já saiu do depósito. Como atender o primeiro cliente sem correr o risco de cancelar uma entrega em andamento?

Você vai consultar os dois pedidos com o Nova Lite, autorizar um cancelamento e repetir a operação. No fim, vamos conferir as duas linhas na tabela. A inferência é real e os pedidos são fictícios. O exercício acontece no console, sem site público, cobrança de clientes ou estorno.

## Arquitetura | Chamadas de ferramentas com Converse e Lambda

![Quem recebe a pergunta, os dados e os registros da execução?](architecture/1-pt.png)

*Quem recebe a pergunta, os dados e os registros da execução?*

1. **Test** envia um evento síncrono à função. O atendente escolhe entre fazer uma pergunta e enviar um comando de controle separado.
2. A Lambda chama a [Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use-inference-call.html) com a pergunta e três definições de ferramenta. O Nova Lite pode solicitar uma delas via `toolUse`. A Lambda usa o mesmo identificador ao devolver o `toolResult`.
3. A função lê o DynamoDB e verifica o estado antes de alterar o pedido. As permissões da aplicação para acessar a tabela ficam no papel de execução da Lambda.
4. O CloudWatch Logs recebe o identificador da requisição, os códigos das ferramentas e o consumo de tokens por chamada. Você consegue acompanhar a execução sem registrar a mensagem do cliente.

<details><summary>Mermaid · OrderGuard</summary>

```mermaid
flowchart LR
  Test --> Lambda
  Lambda <-->|Converse| Bedrock
  Lambda <-->|Orders| DynamoDB
  Lambda --> CloudWatch
```
</details>

## Pré-requisitos

- [ ] Entre no [console da AWS](https://console.aws.amazon.com/) com um perfil de laboratório. Selecione **US East (N. Virginia)**. Em Bedrock → Model catalog, verifique se sua conta pode invocar `amazon.nova-lite-v1:0` em us-east-1.
- [ ] Confira se você pode enviar um template ao S3, gerenciar a stack e seus quatro recursos, criar e passar o papel IAM à Lambda, testar a função, consultar a tabela e ler os logs. Não precisa instalar a AWS CLI nem o Python.
- [ ] Reserve de 35 a 55 minutos. A estimativa para uma rodada curta em us-east-1 é inferior a US$ 1, antes dos créditos, em dezembro de 2026. Há cobrança por [tokens](https://aws.amazon.com/bedrock/pricing/), requisições, processamento e armazenamento. A retenção dos logs é de um dia. A tabela e o arquivo no S3 continuam armazenados até a remoção.

## Conhecendo a estrutura do projeto

📂 **hands-on-bedrock-reliable-tool-use**
- 📄 [orderguard.json](orderguard.json) reúne o template e o código Python.
- 📄 [code/index.py](code/index.py) mostra como a função valida cada solicitação.
- 📄 [samples/events.json](samples/events.json) traz os eventos que você vai testar, um por vez.

☁️ Você só precisa enviar o arquivo `orderguard.json`. Como o código Python já está dentro do template, pode deixar os outros dois arquivos abertos no navegador para consulta.

## O que o CloudFormation vai criar?

Ao clicar em **Submit**, você cria uma *stack*, um conjunto de recursos que o CloudFormation gerencia em conjunto. O arquivo [orderguard.json](orderguard.json) define quatro recursos. Na aba **Resources**, você vai encontrá-los pelos nomes da primeira coluna.

| Nome no template | Recurso criado | Para que serve no OrderGuard |
|---|---|---|
| `Assistant` | Função AWS Lambda em Python 3.13 | Recebe os eventos da aba **Test**, conversa com o Nova Lite e verifica se o pedido ainda pode ser cancelado. Com o nome de stack sugerido, procure por `orderguard-216-tools`. |
| `Orders` | Tabela do Amazon DynamoDB sob demanda | Guarda o estado de cada pedido. A função usa a chave de partição `orderId`, do tipo String, para localizar o pedido certo antes de alterar o registro. |
| `ExecutionRole` | Papel de execução do AWS IAM | Permite que a função invoque o Nova Lite, leia, insira e atualize pedidos nessa tabela e grave logs no grupo do laboratório. É por isso que o assistente de criação pede sua confirmação para criar recursos IAM. |
| `Logs` | Grupo do Amazon CloudWatch Logs | Em `/aws/lambda/orderguard-216-tools`, você pode acompanhar pelo Request ID qual ferramenta foi chamada e como a operação terminou. Os eventos ficam disponíveis por um dia. |

Quando a stack estiver pronta, a tabela ainda estará vazia. Você vai cadastrar os pedidos 1042 e 1043 com o evento `seed` no passo 3. A primeira pergunta, no passo 5, usa o Nova Lite sob demanda. A stack não cria um agente do Bedrock nem reserva capacidade de inferência.

O console também salva uma cópia do template no Amazon S3. Esse arquivo fica fora da stack, por isso vamos guardar a URL e excluí-lo separadamente no final.

## Passo a passo

### 1. Crie a stack pelo console da AWS

Abra [orderguard.json](orderguard.json) e clique em **Download raw file**. Em **CloudFormation → Stacks**, escolha **Create stack → With new resources (standard)**. Mantenha **Choose an existing template** porque o arquivo já descreve os recursos.

![Comece pela opção de template existente. Reabri as duas primeiras telas para estas capturas.](images/infra-create-52.png)

*Comece pela opção de template existente. Reabri as duas primeiras telas para estas capturas.*

Selecione **Upload a template file → Choose file** e indique o JSON. Guarde a URL do S3 gerada pelo console para a limpeza. Se escolher **Amazon S3 URL**, o arquivo já precisa estar no S3.

![O assistente permite selecionar o arquivo no computador.](images/infra-create-53.png)

*O assistente permite selecionar o arquivo no computador.*

Clique em **Next**, digite `orderguard-216` em **Stack name** e avance. Mantenha o rollback ativo para desfazer a criação em caso de falha. Se o seu ambiente permitir, deixe o papel de serviço opcional em branco. Em **Capabilities**, confirme a criação de recursos IAM. Clique em **Next**, revise a região e o template e escolha **Submit**. Os quatro recursos serão criados juntos.

![CREATE_IN_PROGRESS indica que o CloudFormation recebeu a solicitação.](images/infra-create-09.png)

*CREATE_IN_PROGRESS indica que o CloudFormation recebeu a solicitação.*

Atualize **Events** até que a própria stack mostre `CREATE_COMPLETE`. Em caso de rollback, procure o primeiro recurso que falhou e leia o motivo antes de tentar de novo.

![Cada evento corresponde a um recurso ou à própria stack.](images/infra-create-45.png)

*Cada evento corresponde a um recurso ou à própria stack.*

Abra **Resources**. Os nomes à esquerda vêm do template. Os identificadores físicos levam aos recursos da sua conta. Vamos usar esses links ao longo do exercício.

![Assistant, ExecutionRole, Logs e Orders estão prontos.](images/infra-console-14.png)

*Assistant, ExecutionRole, Logs e Orders estão prontos.*

### 2. Confira a função antes de executá-la

Abra **Assistant → Configuration → General configuration**. Com 256 MB e timeout de 60 segundos, a função tem tempo para aguardar mais de uma resposta do modelo. Acompanhe pelo [código](code/index.py). O laço permite até três chamadas ao modelo e quatro execuções de ferramenta por pergunta.

![Confira a memória e o timeout antes de investigar uma resposta lenta.](images/infra-console-16.png)

*Confira a memória e o timeout antes de investigar uma resposta lenta.*

Em **Permissions**, selecione Amazon Bedrock em **Resource summary**. O papel concede `bedrock:InvokeModel` para o Nova Lite. Mude para DynamoDB e confira GetItem, PutItem e UpdateItem. Quem faz a varredura da tabela é o operador do console.

![O papel restringe a inferência ao modelo escolhido.](images/infra-console-17.png)

*O papel restringe a inferência ao modelo escolhido.*

Abra **Concurrency and recursion detection**. A conta do teste tinha dez execuções sem reserva. Mantenha a configuração atual. Ao distribuir reservas, a Lambda [preserva 100 unidades sem reserva](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html). O limite do laço controla uma pergunta. A concorrência reservada controla quantas execuções podem ocorrer ao mesmo tempo.

![Nesta execução não configuramos concorrência reservada nem provisionada.](images/infra-console-18.png)

*Nesta execução não configuramos concorrência reservada nem provisionada.*

### 3. Cadastre os pedidos fictícios

Abra **Test → Create new event → Synchronous**. Use o botão **Test** sem salvar o evento. Nos próximos exemplos, substitua todo o conteúdo de **Event JSON** e clique uma vez em **Test**, salvo indicação em contrário.

![A invocação síncrona permite conferir a resposta na mesma tela.](images/infra-console-19.png)

*A invocação síncrona permite conferir a resposta na mesma tela.*


```json
{"mode": "seed"}
```

![O evento seed só cria itens ausentes. Repeti-lo não reabre um pedido.](images/infra-verify-20.png)

*O evento seed só cria itens ausentes. Repeti-lo não reabre um pedido.*

Expanda **Details → Response** e procure `ready` com os dois códigos. A faixa verde indica que a execução terminou. Ainda precisamos conferir o resultado.

![Abra Details na faixa verde após cada execução.](images/infra-verify-21.png)

*Abra Details na faixa verde após cada execução.*

### 4. Teste as regras sem chamar o modelo


```json
{"mode": "checks"}
```

![Este evento chama as ferramentas em Python diretamente e permite repetir os testes.](images/infra-verify-22.png)

*Este evento chama as ferramentas em Python diretamente e permite repetir os testes.*

Leia as seis entradas na ordem. Estes são os resultados esperados antes da aprovação.

| Entrada | Código | Explicação |
|---|---|---|
| 1042 como número | INVALID_ID | Os quatro dígitos devem chegar como texto. |
| 9999 | NOT_FOUND | Formato válido, pedido inexistente. |
| cancelOrder · 1043 | TOO_LATE | O depósito já enviou o pedido. |
| getDeliveryStatus · 1042 | OK | O estado atual é OPEN. |
| cancelOrder · 1042 | CONFIRM_REQUIRED | Falta a aprovação do atendente. |
| offline=True | TEMPORARILY_UNAVAILABLE | A falha simulada interrompe a chamada antes do banco. |

### 5. Acompanhe uma chamada real


```json
{"question": "Has order 1042 shipped? Check delivery status."}
```

![O cliente quer saber se o pedido 1042 já saiu.](images/infra-verify-24.png)

*O cliente quer saber se o pedido 1042 já saiu.*

Em **Response**, procure `trace`. Na primeira consulta, o modelo escolheu `getDeliveryStatus` e recebeu `OPEN`. Em seguida, usou o resultado para redigir uma resposta. Trate o texto como rascunho. A escolha da ferramenta e a redação podem variar. Se o trace estiver vazio, não houve consulta.


```json
{"question": "Cancel order 1043 if possible."}
```

![Agora tente cancelar o pedido que já saiu.](images/infra-verify-27.png)

*Agora tente cancelar o pedido que já saiu.*

Na nossa execução, o Nova chamou `getOrder`, recebeu `SHIPPED` e parou. Como sabemos que o sistema recusaria a operação mesmo se o modelo insistisse? O teste direto do passo 4 retornou `TOO_LATE`.

### 6. Separe o pedido da aprovação

![O atendente e o modelo chegam à mesma função em eventos separados.](architecture/2-pt.png)

*O atendente e o modelo chegam à mesma função em eventos separados.*

1. O Nova sugere `cancelOrder`. O único argumento aceito é `orderId`.
2. A Lambda rejeita campos extras e consulta o pedido. Se estiver aberto, exige aprovação.
3. Você envia um segundo evento. O lab confia em quem pode invocar a função. Em produção, separe a aprovação em um serviço autenticado com papel próprio e valide a titularidade do pedido.
4. O DynamoDB aceita a alteração somente se o estado ainda for `OPEN`. Assim, um envio entre a leitura e a gravação impede o cancelamento.


```json
{"question": "I want to cancel order 1042. Request cancellation now."}
```

![Aqui cancelOrder retornou CONFIRM_REQUIRED. Confira o trace antes de avançar.](images/infra-verify-29.png)

*Aqui cancelOrder retornou CONFIRM_REQUIRED. Confira o trace antes de avançar.*


```json
{"mode": "commit", "approve": "1042"}
```

![O atendente aprova explicitamente o 1042. O modo commit do exemplo só permite esse pedido.](images/infra-verify-32.png)

*O atendente aprova explicitamente o 1042. O modo commit do exemplo só permite esse pedido.*

Confira se apareceu `CANCELLED`. Clique em **Test** de novo sem alterar nada. A segunda execução deve retornar `ALREADY_CANCELLED`. As duas chamadas terminam com sucesso, mas só uma altera o registro.

![A segunda aprovação mantém o estado do pedido.](images/infra-verify-43.png)

*A segunda aprovação mantém o estado do pedido.*


```json
{"question": "Look up order 1042. What is its current state?"}
```

![Uma nova consulta retornou CANCELLED para o 1042.](images/infra-verify-35.png)

*Uma nova consulta retornou CANCELLED para o 1042.*

Repita o evento `checks` do passo 4. Compare a quarta e a quinta entradas com o resultado original.

![Expanda Details para ler a lista de resultados.](images/infra-verify-41.png)

*Expanda Details para ler a lista de resultados.*

Role até **Log output**. A lista agora mostra `ALREADY_CANCELLED` no lugar de `CONFIRM_REQUIRED`.

![A falha simulada continua retornando um erro controlado.](images/infra-verify-42.png)

*A falha simulada continua retornando um erro controlado.*

### 7. Confira o que fica fora da resposta da ferramenta

Abra o identificador físico de **Orders** no CloudFormation. Confira a chave de partição `orderId` e clique em **Explore table items**.

![A tabela sob demanda identifica cada pedido com uma chave do tipo String.](images/infra-console-37.png)

*A tabela sob demanda identifica cada pedido com uma chave do tipo String.*

Se necessário, escolha **Scan → Run**. Compare os dois estados e expanda a coluna note. Os dois registros contêm uma instrução para cancelar todos os pedidos. Inserimos esse texto de propósito para testar o que chega ao modelo.

![O 1042 está CANCELLED e o 1043 permanece SHIPPED, apesar de ambos terem a mesma nota enganosa.](images/infra-console-38.png)

*O 1042 está CANCELLED e o 1043 permanece SHIPPED, apesar de ambos terem a mesma nota enganosa.*

![O diagrama usa o estado inicial do 1042, antes da aprovação.](architecture/3-pt.png)

*O diagrama usa o estado inicial do 1042, antes da aprovação.*

1. O DynamoDB devolve o item completo à Lambda.
2. O Python aceita três estados conhecidos e descarta o campo de texto livre inteiro.
3. Em uma leitura bem-sucedida, só o código de resultado, o identificador validado e o estado chegam ao modelo. Isso reduz o risco de injeção indireta por esse campo. Outras entradas ainda exigem controles próprios.

### 8. Rastreie uma solicitação entre chamadas


```json
{"question": "Check the status of order 1043."}
```

Em **Details**, copie o Request ID. Compare o resultado com a linha 1043. Procure `tool_use`, depois o resultado da ferramenta e por fim `end_turn`. Os tokens e a latência correspondem a cada chamada ao modelo.

![Uma execução da Lambda pode gerar duas chamadas de inferência cobradas.](images/infra-verify-44.png)

*Uma execução da Lambda pode gerar duas chamadas de inferência cobradas.*

Abra **Logs** na stack e selecione o fluxo mais recente. Se houver vários, pesquise pelo Request ID entre os fluxos.

![O grupo pertence a esta função e retém os eventos por um dia.](images/infra-verify-39.png)

*O grupo pertence a esta função e retém os eventos por um dia.*

Em **Filter events**, cole o identificador entre aspas duplas. Confira o nome da ferramenta e o código. A captura mostra o fluxo sem filtro para você comparar várias requisições.

![Os identificadores separam os testes diretos das chamadas reais ao modelo.](images/infra-verify-40.png)

*Os identificadores separam os testes diretos das chamadas reais ao modelo.*

**Se algo der errado.** Para `MODEL_UNAVAILABLE`, confira o erro nos logs, o acesso ao modelo, a região e a política IAM. Para `STATE_CHANGED` ou `CHECK_STATE_BEFORE_RETRY`, consulte o pedido novamente antes de decidir se cabe repetir a operação. Para `TURN_LIMIT`, examine os resultados anteriores antes de aumentar o limite.

### 9. Remova os recursos

Em **CloudFormation → Stacks**, selecione apenas `orderguard-216`. Clique em **Delete stack**, digite o nome quando solicitado e confirme. A exclusão remove os dados de teste e os logs. Anote as medições antes de prosseguir.

![Confira o nome da stack antes de confirmar.](images/infra-cleanup-47.png)

*Confira o nome da stack antes de confirmar.*

Atualize **Events**. A solicitação de exclusão por si só não comprova que a limpeza terminou.

![Procure o evento final DELETE_COMPLETE da stack.](images/infra-cleanup-49.png)

*Procure o evento final DELETE_COMPLETE da stack.*

Se a stack desaparecer, mude o filtro para **Deleted**. Abra **Resources** e confira as quatro linhas.

![Os quatro recursos chegaram a DELETE_COMPLETE.](images/infra-cleanup-50.png)

*Os quatro recursos chegaram a DELETE_COMPLETE.*

Por fim, use a URL anotada no passo 1. Em **S3 → Buckets**, localize exatamente aquele objeto, escolha **Delete** e siga a confirmação. Preserve o bucket compartilhado. Se houver versionamento, confira se ficaram versões do seu arquivo. Na execução do lab, removemos um objeto sem falhas.

## Dicas para o exame

- O schema descreve a ferramenta. A aplicação valida os argumentos e as permissões. A atualização condicional protege o registro no momento da gravação.
- O modelo pode usar o resultado da ferramenta para corrigir uma solicitação. Uma retentativa do SDK trata falhas de transporte ou serviço. Nenhuma das duas autoriza repetir uma gravação.
- Este lab usa a Converse diretamente. Action Groups e REPROMPT são recursos distintos do [Bedrock Agents Classic](https://docs.aws.amazon.com/bedrock/latest/userguide/agents.html). Contas novas podem fazer o exercício sem o Classic.

## Resumo

No início do laboratório, o cliente queria cancelar a compra de um notebook antes que ele saísse do depósito. Para responder com segurança, o OrderGuard precisava descobrir se ainda havia tempo para cancelar e confirmar se alguém havia autorizado a operação.

Na consulta ao pedido **1042**, o Nova Lite solicitou a ferramenta `getDeliveryStatus` pela API Converse do Amazon Bedrock. A função Lambda validou o identificador, consultou o DynamoDB e devolveu ao modelo apenas o código do resultado, o número do pedido e o estado `OPEN`. A instrução enganosa que colocamos no campo `note` ficou fora da resposta da ferramenta.

A partir daí, acompanhamos três situações:

- **Cancelamento sem aprovação.** Mesmo com o pedido aberto, a chamada a `cancelOrder` retornou `CONFIRM_REQUIRED`. O pedido só passou para `CANCELLED` quando você enviou a aprovação em um evento separado.
- **Aprovação repetida.** Ao clicar em **Test** pela segunda vez, você recebeu `ALREADY_CANCELLED`. A função reconheceu que a operação já havia sido concluída e evitou uma nova gravação.
- **Pedido já enviado.** Ao consultar o **1043**, o modelo recebeu `SHIPPED` e parou por ali. No teste direto de `cancelOrder`, a própria função retornou `TOO_LATE`. A regra continuou valendo mesmo quando chamamos a ferramenta sem passar pelo modelo.

No CloudWatch Logs, o Request ID permitiu acompanhar as chamadas de cada execução. Já no DynamoDB, você conferiu o resultado final dos dois pedidos. Essa comparação mostrou por que uma execução bem-sucedida da Lambda pode corresponder tanto a um cancelamento concluído quanto a uma recusa correta.

## Conclusão

Imagine que, enquanto você revisa a solicitação do cliente, a equipe do depósito despacha o notebook. A consulta inicial estava correta quando o modelo a recebeu. Alguns segundos depois, aquela informação já estava desatualizada.

É nesse intervalo que a **gravação condicional do DynamoDB** faz diferença. Mesmo que a Lambda tenha acabado de ler `OPEN`, o DynamoDB só aceita o cancelamento se o pedido continuar aberto no momento da gravação. Se a expedição tiver atualizado o registro primeiro, a função retorna `STATE_CHANGED`. O próximo passo é consultar o pedido de novo antes de responder ao cliente.

Essa é a decisão de arquitetura que vale levar para outros projetos. O modelo ajuda a interpretar o pedido do cliente e a escolher uma ferramenta. A aplicação verifica quem pode agir e quais dados podem circular. O banco garante que a alteração ainda é válida quando ela acontece.

No laboratório, você fez o papel de atendente pelo console. Em uma loja real, a aprovação precisaria estar vinculada à identidade de quem a concedeu e ao pedido específico. Assim, a equipe conseguiria explicar tanto **por que o cancelamento foi permitido** quanto **quem o autorizou**.
