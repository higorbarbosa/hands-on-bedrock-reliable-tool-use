import json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
def resource(kind, **props):
    return {"Type": "AWS::"+kind, "Properties": props}
def allow(actions, arn):
    return dict(Effect="Allow", Action=actions.split(), Resource=arn)
def arn(name):
    return {"Fn::GetAtt": [name, "Arn"]}
trust = dict(Effect="Allow", Principal={"Service":"lambda.amazonaws.com"}, Action="sts:AssumeRole")
policy = dict(Version="2012-10-17", Statement=[
    allow("dynamodb:GetItem dynamodb:UpdateItem dynamodb:PutItem", arn("Orders")),
    allow("bedrock:InvokeModel","arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-lite-v1:0"),
    allow("logs:CreateLogStream logs:PutLogEvents", arn("Logs"))])
resources = {
    "Orders":resource("DynamoDB::Table", BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[dict(AttributeName="orderId", AttributeType="S")],
        KeySchema=[dict(AttributeName="orderId", KeyType="HASH")]),
    "Logs":resource("Logs::LogGroup",LogGroupName={"Fn::Sub":"/aws/lambda/${AWS::StackName}-tools"},RetentionInDays=1),
    "ExecutionRole":resource("IAM::Role", AssumeRolePolicyDocument=dict(Version="2012-10-17",Statement=[trust]),
        Policies=[dict(PolicyName="OrderGuardTools", PolicyDocument=policy)]),
    "Assistant":resource("Lambda::Function", FunctionName={"Fn::Sub":"${AWS::StackName}-tools"},
        Role=arn("ExecutionRole"),Runtime="python3.13",Handler="index.handler",Timeout=60,MemorySize=256,
        Environment={"Variables":{"ORDERS":{"Ref":"Orders"}}},Code={"ZipFile":(root/"code/index.py").read_text()})}
(root/"orderguard.json").write_text(json.dumps(dict(Description="OrderGuard - controlled tool use in us-east-1", Resources=resources), indent=2)+"\n")
