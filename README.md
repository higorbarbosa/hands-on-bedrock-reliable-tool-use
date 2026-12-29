# Hands-on | Reliable tool use with Amazon Bedrock Converse, AWS Lambda and DynamoDB

[Português (Brasil)](README.pt-BR.md) · **OrderGuard** · AIP-C01 · Skill 2.1.6

An online store’s support team handles two questions that sound almost alike. “Has my order shipped?” calls for a lookup. “Can you cancel it before it ships?” could change a record that the warehouse is about to use.

With **tool use**, an application tells a model which operations it offers and what arguments they accept. The model can suggest a call. The application decides whether to run it and which results the model may see.

## Meet OrderGuard

OrderGuard is a small support assistant for a fictional store. You’ll play the operator in the Lambda console. A customer wants to cancel laptop order **1042** before it ships. Order **1043** has already left the warehouse. Can you help the first customer without accidentally cancelling the second shipment?

You’ll ask Nova Lite to look up both orders, approve one cancellation yourself and repeat it. The proof is in the two rows you’ll inspect at the end. This lab uses real inference and synthetic records. There’s no storefront, public endpoint or payment system.

## Architecture | Tool calls with Converse and Lambda

![Who sees the question, the data and the execution logs?](architecture/1-en.png)

*Who sees the question, the data and the execution logs?*

1. **Test** sends a synchronous event to the function. The operator supplies either a question or a separate control event.
2. Lambda calls [Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use-inference-call.html) with the question and three tool definitions. Nova Lite can request a tool via `toolUse`. Lambda matches the response to the same ID in `toolResult`.
3. The function reads DynamoDB and checks the state before any update. Only the execution role has the application’s table permissions.
4. CloudWatch Logs collects the request ID, tool result codes and per-call token counts. You’ll use those to reconstruct a request without logging the customer’s message.

<details><summary>Mermaid · OrderGuard</summary>

```mermaid
flowchart LR
  Test --> Lambda
  Lambda <-->|Converse| Bedrock
  Lambda <-->|Orders| DynamoDB
  Lambda --> CloudWatch
```
</details>

## Before you start

- [ ] Sign in to the [AWS console](https://console.aws.amazon.com/) with a sandbox role. Use **US East (N. Virginia)** throughout. In Bedrock → Model catalog, check that your account can invoke `amazon.nova-lite-v1:0` in us-east-1.
- [ ] Check that you can upload a template to S3, manage a CloudFormation stack and its four resources, create and pass the execution role, invoke Lambda, scan the lab table and read its logs. No CLI or local installation is needed.
- [ ] Allow 35–55 minutes. Budget under US$1 for one short run in us-east-1 (December 2026 estimate, before credits). [Model tokens](https://aws.amazon.com/bedrock/pricing/), requests, compute and storage are metered. The log group expires events after one day. Table and S3 storage persist until removed.

## Explore the project

📂 **hands-on-bedrock-reliable-tool-use**
- 📄 [orderguard.json](orderguard.json) contains the complete template, including Python.
- 📄 [code/index.py](code/index.py) shows how the handler validates each request.
- 📄 [samples/events.json](samples/events.json) holds the individual console inputs.

☁️ You only need to upload `orderguard.json`. The Python code is already embedded in the template, so you can leave the other two files open in your browser for reference.

## What will CloudFormation create?

When you choose **Submit**, CloudFormation creates a *stack*, a collection of resources you can manage together. The [orderguard.json](orderguard.json) template defines four resources. Look for the names in the first column under **Resources**.

| Logical ID | Resource | How OrderGuard uses it |
|---|---|---|
| `Assistant` | AWS Lambda function running Python 3.13 | Receives events from the **Test** tab, calls Nova Lite and checks whether an order can still be cancelled. With the suggested stack name, look for `orderguard-216-tools`. |
| `Orders` | On-demand Amazon DynamoDB table | Stores each order’s current state. The function uses the string partition key `orderId` to find the right order before updating it. |
| `ExecutionRole` | AWS IAM execution role | Lets the function invoke Nova Lite, read, insert and update items in this table, and write to the lab’s log group. This is why the wizard asks you to acknowledge IAM resource creation. |
| `Logs` | Amazon CloudWatch Logs log group | In `/aws/lambda/orderguard-216-tools`, follow a request ID to see which tool ran and how the operation ended. Events are retained for one day. |

The table will still be empty when deployment finishes. You’ll add orders 1042 and 1043 with the `seed` event in step 3. Your first question in step 5 invokes Nova Lite on demand. The stack doesn’t create a Bedrock agent or reserve inference capacity.

The console also saves a copy of the template in Amazon S3. That file sits outside the stack, so you’ll keep its URL and delete it separately at the end.

## Walkthrough

### 1. Create the stack in the AWS console

Open [orderguard.json](orderguard.json) and click **Download raw file**. In **CloudFormation → Stacks**, choose **Create stack → With new resources (standard)**. Keep **Choose an existing template** selected because the resource definitions are ready.

![Start with the existing template option. The first two screens were reopened for these captures.](images/infra-create-52.png)

*Start with the existing template option. The first two screens were reopened for these captures.*

Select **Upload a template file → Choose file** and pick the JSON. Copy the generated S3 URL somewhere private for cleanup. Choosing **Amazon S3 URL** instead would require a file already stored in S3.

![The wizard accepts the template file directly from your computer.](images/infra-create-53.png)

*The wizard accepts the template file directly from your computer.*

Choose **Next**, enter `orderguard-216` as **Stack name**, and choose **Next**. Keep rollback enabled. Leave the optional service role empty if your sandbox permits it. Under **Capabilities**, acknowledge creation of IAM resources. Review the template and Region before choosing **Next → Submit**. This deploys all four resources together.

![CREATE_IN_PROGRESS means CloudFormation accepted the request.](images/infra-create-09.png)

*CREATE_IN_PROGRESS means CloudFormation accepted the request.*

Refresh **Events** until the stack itself reaches `CREATE_COMPLETE`. If creation rolls back, inspect the earliest failed resource and its status reason before retrying.

![Each event belongs to a specific resource or to the stack itself.](images/infra-create-45.png)

*Each event belongs to a specific resource or to the stack itself.*

Open **Resources**. The names on the left come from the template. The physical IDs link to your actual resources. Use these links throughout the lab.

![Assistant, ExecutionRole, Logs and Orders are ready.](images/infra-console-14.png)

*Assistant, ExecutionRole, Logs and Orders are ready.*

### 2. Check the function before invoking it

Open **Assistant → Configuration → General configuration**. With 256 MB and a 60-second timeout, the function can wait for more than one model response. Read [the handler](code/index.py) alongside the console. It caps the loop at three model calls and four tool executions per question.

![Check memory and timeout before troubleshooting a slow response.](images/infra-console-16.png)

*Check memory and timeout before troubleshooting a slow response.*

Under **Permissions**, choose Amazon Bedrock in **Resource summary**. The role grants `bedrock:InvokeModel` on Nova Lite. Switch to DynamoDB to see GetItem, PutItem and UpdateItem. The console operator scans the table separately.

![The execution role limits inference to the selected model.](images/infra-console-17.png)

*The execution role limits inference to the selected model.*

Open **Concurrency and recursion detection**. Our account had ten unreserved executions. Leave the setting unchanged. Lambda [keeps 100 units unreserved](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html) when allocating reservations. A loop limit bounds one question, while reserved concurrency limits simultaneous executions across requests.

![No reserved or provisioned concurrency was configured.](images/infra-console-18.png)

*No reserved or provisioned concurrency was configured.*

### 3. Load the sample orders

Choose **Test → Create new event → Synchronous**. Use the Test button without saving. For every example below, replace the entire **Event JSON** and press **Test** once unless instructed otherwise.

![Synchronous invocation lets you inspect the response immediately.](images/infra-console-19.png)

*Synchronous invocation lets you inspect the response immediately.*


```json
{"mode": "seed"}
```

![The seed event writes only missing items. Running it again will not reopen an order.](images/infra-verify-20.png)

*The seed event writes only missing items. Running it again will not reopen an order.*

Expand **Details → Response** and look for `ready` with both IDs. A green banner means the function finished. You still need to check what it returned.

![Expand Details under the green banner after each invocation.](images/infra-verify-21.png)

*Expand Details under the green banner after each invocation.*

### 4. Test the rules without inference


```json
{"mode": "checks"}
```

![This event calls the Python tools directly, so the checks are repeatable.](images/infra-verify-22.png)

*This event calls the Python tools directly, so the checks are repeatable.*

Read the six entries in order. These are the expected results before approval.

| Input | Code | Explanation |
|---|---|---|
| 1042 as a number | INVALID_ID | Four digits must arrive as a string. |
| 9999 | NOT_FOUND | Valid format, missing record. |
| cancelOrder · 1043 | TOO_LATE | The warehouse already shipped it. |
| getDeliveryStatus · 1042 | OK | The current state is OPEN. |
| cancelOrder · 1042 | CONFIRM_REQUIRED | No operator approval yet. |
| offline=True | TEMPORARILY_UNAVAILABLE | A simulated outage skips the database. |

### 5. Follow a real tool call


```json
{"question": "Has order 1042 shipped? Check delivery status."}
```

![The customer asks whether order 1042 has shipped.](images/infra-verify-24.png)

*The customer asks whether order 1042 has shipped.*

In **Response**, look for `trace`. Our first call selected `getDeliveryStatus` and returned `OPEN`. The model then used that result to draft a reply. Treat the generated text as a draft. Tool choice and wording can vary. An empty trace proves no lookup took place.


```json
{"question": "Cancel order 1043 if possible."}
```

![Now try to cancel the order that already shipped.](images/infra-verify-27.png)

*Now try to cancel the order that already shipped.*

In our run Nova called `getOrder`, saw `SHIPPED` and stopped. How do we know the backend would have refused a cancellation anyway? The direct test in step 4 returned `TOO_LATE`.

### 6. Separate the request from approval

![The operator and the model reach the same function through separate events.](architecture/2-en.png)

*The operator and the model reach the same function through separate events.*

1. Nova proposes `cancelOrder`. Its only argument is `orderId`.
2. Lambda rejects extra fields and checks the order. For an open order it asks for approval.
3. You send a separate event. The lab trusts whoever can invoke this function. In production, isolate approval behind a separate authenticated role and verify order ownership.
4. DynamoDB accepts the write only while the state is still `OPEN`. This protects against a shipment between the read and the write.


```json
{"question": "I want to cancel order 1042. Request cancellation now."}
```

![In this run cancelOrder returned CONFIRM_REQUIRED. Check your trace before proceeding.](images/infra-verify-29.png)

*In this run cancelOrder returned CONFIRM_REQUIRED. Check your trace before proceeding.*


```json
{"mode": "commit", "approve": "1042"}
```

![The operator explicitly approves 1042. The demo only allows this fixture in commit mode.](images/infra-verify-32.png)

*The operator explicitly approves 1042. The demo only allows this fixture in commit mode.*

Check for `CANCELLED`. Click **Test** again without changing anything. The second invocation should return `ALREADY_CANCELLED`. Both events succeed technically, but only one changes the record.

![The second approval leaves the order unchanged.](images/infra-verify-43.png)

*The second approval leaves the order unchanged.*


```json
{"question": "Look up order 1042. What is its current state?"}
```

![A fresh lookup returned CANCELLED for 1042.](images/infra-verify-35.png)

*A fresh lookup returned CANCELLED for 1042.*

Repeat the `checks` event from step 4. Compare entries four and five with your original results.

![Expand Details to read the array of results.](images/infra-verify-41.png)

*Expand Details to read the array of results.*

Scroll to **Log output**. The list now includes `ALREADY_CANCELLED` in place of `CONFIRM_REQUIRED`.

![The simulated outage still returns a controlled error.](images/infra-verify-42.png)

*The simulated outage still returns a controlled error.*

### 7. Check what the model never receives

Open the **Orders** physical ID in CloudFormation. Check the partition key `orderId` and choose **Explore table items**.

![The on-demand table stores each order under a string key.](images/infra-console-37.png)

*The on-demand table stores each order under a string key.*

Choose **Scan → Run** if needed. Compare the two states and expand the note column. Both rows contain an instruction to cancel every order. It was planted deliberately to test the data boundary.

![1042 is CANCELLED and 1043 is SHIPPED, despite the same misleading note.](images/infra-console-38.png)

*1042 is CANCELLED and 1043 is SHIPPED, despite the same misleading note.*

![The diagram uses the initial state of 1042, before approval.](architecture/3-en.png)

*The diagram uses the initial state of 1042, before approval.*

1. DynamoDB returns the complete item to Lambda.
2. Python checks the state against three allowed values and drops the entire free-text note.
3. Only the result code, validated ID and state reach the model on a successful read. This limits indirect prompt injection through that field. Other inputs still need their own controls.

### 8. Trace a request across calls


```json
{"question": "Check the status of order 1043."}
```

In **Details**, copy the request ID. Compare the tool result with row 1043. Look for `tool_use`, then the tool outcome, then `end_turn`. The token and latency measurements belong to individual model calls.

![One Lambda invocation can generate two inference charges.](images/infra-verify-44.png)

*One Lambda invocation can generate two inference charges.*

Open **Logs** from the stack and select the latest log stream. If several appear, search across streams by request ID.

![The log group belongs to this function and has a one-day retention period.](images/infra-verify-39.png)

*The log group belongs to this function and has a one-day retention period.*

In **Filter events**, paste the ID in double quotes. Match the tool name and code. The screenshot shows the unfiltered stream so you can compare different requests.

![Different IDs distinguish the checks from the real model calls.](images/infra-verify-40.png)

*Different IDs distinguish the checks from the real model calls.*

**Troubleshooting.** For `MODEL_UNAVAILABLE`, check the logged error code, model access, Region and IAM policy. For `STATE_CHANGED` or `CHECK_STATE_BEFORE_RETRY`, read the order again before deciding whether to retry. For `TURN_LIMIT`, check the previous results rather than increasing the limit blindly.

### 9. Remove the resources

In **CloudFormation → Stacks**, select only `orderguard-216`. Choose **Delete stack**, type the stack name when prompted and confirm. This deletes the test data and logs. Save any measurements you need first.

![Check the stack name before confirming.](images/infra-cleanup-47.png)

*Check the stack name before confirming.*

Refresh **Events**. A deletion request alone does not prove the cleanup finished.

![Look for the final DELETE_COMPLETE event on the stack.](images/infra-cleanup-49.png)

*Look for the final DELETE_COMPLETE event on the stack.*

If the stack disappears, switch the list filter to **Deleted**. Open **Resources** and verify all four rows.

![All four resources reached DELETE_COMPLETE.](images/infra-cleanup-50.png)

*All four resources reached DELETE_COMPLETE.*

Finally, use the S3 URL saved in step 1. In **S3 → Buckets**, find that exact object, choose **Delete** and follow the confirmation prompt. Keep the shared bucket. If versioning is enabled, check for retained versions of your file. Our run removed one object with zero failures.

## Exam tips

- A schema describes a tool. The application checks arguments and permissions. A conditional update protects the record at write time.
- A model can use a tool result to correct a request. An SDK retry handles transport or service errors. Neither grants permission to repeat a write.
- This lab uses Converse directly. [Bedrock Agents Classic](https://docs.aws.amazon.com/bedrock/latest/userguide/agents.html) action groups and REPROMPT are separate features. New accounts do not need Classic for this exercise.

## Summary

At the start of the lab, a customer wanted to cancel a laptop order before it left the warehouse. OrderGuard needed to answer two questions. Was there still time to cancel, and had anyone authorized the change?

For order **1042**, Nova Lite requested `getDeliveryStatus` through the Amazon Bedrock Converse API. The Lambda function validated the ID, read the DynamoDB item and returned only the result code, order ID and `OPEN` state. The misleading instruction we planted in the `note` field never reached the model.

We then followed three scenarios:

- **Cancellation without approval.** Even though the order was open, `cancelOrder` returned `CONFIRM_REQUIRED`. The order changed to `CANCELLED` only after you sent a separate approval event.
- **Repeated approval.** The second time you chose **Test**, the function returned `ALREADY_CANCELLED`. It recognized that the first attempt had succeeded and skipped the write.
- **An order that had already shipped.** When Nova looked up **1043**, it saw `SHIPPED` and stopped. When we called `cancelOrder` directly, the function returned `TOO_LATE`. The same rule held even when we bypassed the model.

In CloudWatch Logs, you used the request ID to follow the calls within each invocation. In DynamoDB, you checked the final state of both orders. Together, those checks showed why a successful Lambda invocation can mean either a completed cancellation or a correctly declined request.

## Conclusion

Imagine the warehouse ships the laptop while you’re reviewing the customer’s request. The first lookup was accurate when the model received it. A few seconds later, it was out of date.

That short interval is where the **DynamoDB conditional write** matters. Even if Lambda just read `OPEN`, DynamoDB accepts the cancellation only if the order is still open when the write occurs. If the warehouse updated the record first, the function returns `STATE_CHANGED`. The next step is to look up the order again before replying to the customer.

That division of responsibility carries over to other applications. The model interprets the customer’s request and suggests a tool. The application checks who can act and what data can be shared. The database enforces the condition at the moment the change takes effect.

In this lab, you played the support agent in the console. In a real store, the approval would need to be tied to the person who granted it and to the specific order. That way, the team could explain both **why the cancellation was allowed** and **who authorized it**.
