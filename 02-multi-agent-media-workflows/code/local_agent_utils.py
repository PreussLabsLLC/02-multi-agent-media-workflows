"""Ollama models and multimodal structured-output judging for Homework 2."""

import mimetypes
from contextlib import asynccontextmanager

import httpx
from openai import AsyncOpenAI
from pydantic_ai import Agent, BinaryContent, NativeOutput
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from agent_utils import NamedCallback, show_gallery
from local_config import AGENT_MODEL, JUDGE_MAX_TOKENS, JUDGE_MODEL, OLLAMA_URL, loopback_address
from local_memory import agent_slot


class LocalChatModel(OpenAIChatModel):
    async def request(self, messages, model_settings, model_request_parameters):
        # The lease covers just the model request. Tools run after it is released
        # and can safely wait on a diffusion Job that needs the same lease.
        async with agent_slot():
            return await super().request(messages, model_settings, model_request_parameters)

    @asynccontextmanager
    async def request_stream(self, *args, **kwargs):
        async with agent_slot():
            async with super().request_stream(*args, **kwargs) as response:
                yield response


def ollama_model(name):
    loopback_address(OLLAMA_URL)
    client = AsyncOpenAI(
        base_url=OLLAMA_URL,
        api_key="ollama",
        http_client=httpx.AsyncClient(trust_env=False, timeout=600),
    )
    return LocalChatModel(name, provider=OpenAIProvider(openai_client=client))


def lesson_model():
    return ollama_model(AGENT_MODEL)


def image_judge_for(review_type, instructions, model_name=JUDGE_MODEL):
    return Agent(
        model=ollama_model(model_name),
        name="image_judge",
        output_type=NativeOutput(review_type, strict=False),
        instructions=instructions,
        model_settings={"temperature": 0, "max_tokens": JUDGE_MAX_TOKENS},
        retries=2,
    )


async def judge(agent, image, **kwargs):
    media_type, _ = mimetypes.guess_type(image.name)
    return await agent.run(
        ["Review this image.", BinaryContent(data=image.read_bytes(), media_type=media_type)],
        **kwargs,
    )
