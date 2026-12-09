from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

model = OpenAIChatModel(
    "gpt-oss:20b",
    provider=OpenAIProvider(
        base_url="http://localhost:11434/v1",
        api_key="ollama",
    ),
)

agent = Agent(
    model,
    model_settings={
        "extra_body": {
            "num_ctx": 8192
        }
    },
)
result = agent.run_sync("Explain your purpose in one sentence.")
print(result.output)
