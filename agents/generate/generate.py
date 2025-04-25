from langchain_core.prompts import PromptTemplate
from llm.llm import LLM
from agents.agent import Agent
from utils.logger import setup_logger
from config.api_config_reader import ApiConfig
from utils.prompt_cache import PromptCache

PROMPT_FILE = "agents/generate/prompt.txt"
PROMPT_REGENERATE_FILE = "agents/generate/prompt_regenerate.txt"

logger = setup_logger(__name__)

class GenerateAgent(Agent):
    llm: LLM
    def __init__(self, llm: LLM):
        super().__init__()
        self.llm = llm
        logger.info("GenerateAgent initialized.")

    def read_prompt(self) -> str:
        return PromptCache.get_prompt(PROMPT_FILE)

    def read_prompt_file(self, promptFile: str) -> str:
        return PromptCache.get_prompt(promptFile)

    def generate(self, state: dict, config: dict) -> dict:
        """
        Generate answer
        Args:
            state (messages): The current state
        Returns:
            dict: The updated state with generated response
        """
        logger.info("---CALL GENERATE AGENT---")
        messages = state["messages"]
        question = messages[0].content
        last_message = messages[-1]
        docs = last_message.content
        # Prompt
        prompt = PromptTemplate.from_template(self.read_prompt())
        formatted_prompt = prompt.format(context=docs, question=question)
        logger.debug("Query LLM with formatted_prompt: %s ",formatted_prompt)
        response = self.llm.chat_completion(prompt=formatted_prompt)
        logger.debug("Generated response: %s", response)
        logger.info("Generate method complete.")
        return {"messages": [response]}
    
    def regenerate(self, state: dict, config: dict) -> dict:
        """
        Generate answer
        Args:
            state (messages): The current state
        Returns:
            dict: The updated state with generated response
        """
        logger.info("---CALL RE-GENERATE AGENT---")
        messages = state["messages"]
        question = messages[0].content
        docs = messages[1].content
        last_message = messages[-1]
        validation_agent_response = last_message.content
        last_generative_message = messages[-2]
        last_generative_testscript = last_generative_message.content
        logger.debug("Re-Generated response   last_generative_testscript : %s", last_generative_testscript)
        # Prompt
        prompt = PromptTemplate.from_template(self.read_prompt_file(PROMPT_REGENERATE_FILE))
        formatted_prompt = prompt.format(context=docs, question=question, validation_agent_response=validation_agent_response,last_generative_testscript=last_generative_testscript)
        if "NO_RULE_VOILATION" in validation_agent_response:
            logger.info("NO RULE VOILAION Input : Set Output as Previous Response")
            last_message = messages[-2]
            response = last_message.content
        else:
            response = self.llm.chat_completion(prompt=formatted_prompt)
        logger.debug("Re-Generated response: %s", response)
        logger.info("Re-Generate method complete.")
        return {"messages": [response]}
