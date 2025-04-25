from langchain_core.prompts import PromptTemplate
from llm.llm import LLM
from agents.agent import Agent
from utils.logger import setup_logger
from config.api_config_reader import ApiConfig
from agents.agent_state import AgentState
from typing import Literal
from agents.retrieve.retrieve import RetrieveAgent
from utils.prompt_cache import PromptCache

PROMPT_FILE = "agents/help/prompt.txt"

logger = setup_logger(__name__)

class HelpAgent(Agent):
    llm: LLM
    def __init__(self, llm: LLM):
        super().__init__()
        self.llm = llm
        logger.info("HelpAgent initialized.")

    def read_prompt(self) -> str:
        return PromptCache.get_prompt(PROMPT_FILE)

    def help(self, state: dict, config: dict) -> dict:
        """
        Help the User Query
        Args:
            state (messages): The current state
        Returns:
            dict: The updated state with generated response
        """
        logger.info("---CALL HELP AGENT---")
        retrieve_agent = RetrieveAgent(self.llm)
        messages = retrieve_agent.retrieve(state,config)
        # messages = state["messages"]
        # question = messages[0].content
        # last_message = messages[-1]
        # docs = last_message.content
        docs = messages["messages"][-1]
        
        # Prompt
        prompt = PromptTemplate.from_template(self.read_prompt())
        formatted_prompt = prompt.format(context=docs)
        logger.debug("Help Agent : Query LLM with formatted_prompt: %s ",formatted_prompt)
        response = self.llm.chat_completion(prompt=formatted_prompt)
        logger.debug("Help Agent : Help response: %s", response)
        logger.info("Help Agent : Help method complete.")
        return {"messages": [response]}
    
  
