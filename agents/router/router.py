from langchain_core.prompts import PromptTemplate
from llm.llm import LLM
from agents.agent import Agent
from utils.logger import setup_logger
from config.api_config_reader import ApiConfig
from agents.agent_state import AgentState
from typing import Literal
from utils.prompt_cache import PromptCache

PROMPT_FILE = "agents/router/prompt.txt"

logger = setup_logger(__name__)

class RouterAgent(Agent):
    llm: LLM
    def __init__(self, llm: LLM):
        super().__init__()
        self.llm = llm
        logger.info("RouterAgent initialized.")

    def read_prompt(self) -> str:
        return PromptCache.get_prompt(PROMPT_FILE)

    def router(self, state: dict, config: dict) -> dict:
        """
        Route the User Query by passing through the state
        Args:
            state (messages): The current state
        Returns:
            dict: The same state without modification
        """
        logger.info("---CALL ROUTER AGENT---")
        # Convert HumanMessage to string if needed
        if "messages" in state:
            messages = state["messages"]
            if isinstance(messages, list) and len(messages) > 0:
                if hasattr(messages[0], 'content'):
                    state["messages"] = [messages[0].content]
        return state

    def route_to_next_agent(self,state: AgentState)->Literal["create_testcase","help","update_testcase","end"]:
        messages = state["messages"]
        question = messages[0].content
        prompt = PromptTemplate.from_template(self.read_prompt())
        formatted_prompt = prompt.format(query=question)
        logger.debug("Router Agent : Query LLM with formatted_prompt: %s ",formatted_prompt)
        
        try:
            response = self.llm.chat_completion(prompt=formatted_prompt)
            logger.debug("Router Agent response: %s", response)
            logger.info("Router Agent : Route method complete.")
            
            response_lower = response.lower()
            if "test_case" in response_lower or "testcase" in response_lower:
                return "create_testcase"
            elif "documentation" in response_lower or "help" in response_lower:
                return "help"
            elif "update" in response_lower or "modify" in response_lower:
                return "update_testcase"
            else:
                return "end"
        except Exception as e:
            logger.error(f"Error in route_to_next_agent: {str(e)}")
            # Default to help if LLM fails
            return "help"
    
  
