from langchain_core.prompts import PromptTemplate
from llm.llm import LLM
from agents.agent import Agent
from utils.logger import setup_logger
from config.api_config_reader import ApiConfig

PROMPT_FILE = "agents/validation/promptRule.txt"

logger = setup_logger(__name__)

class ValidationAgent(Agent):
    llm: LLM
    def __init__(self, llm: LLM):
        super().__init__()
        self.llm = llm
        logger.info("ValidationAgent initialized.")

    def read_prompt(self) -> str:
        return open(PROMPT_FILE).read().strip()

    def validate(self, state: dict, config: dict) -> dict:
        """
        Validation answer
        Args:
            state (messages): The current state
        Returns:
            dict: The updated state with validation response
        """
        logger.info("---CALL VALIDATION AGENT---")
        messages = state["messages"]
        question = messages[0].content
        docs = messages[1].content
        last_message = messages[-1]
        final_response = last_message.content
        # Prompt
        prompt = PromptTemplate.from_template(self.read_prompt())

        logger.debug("Query LLM with prompt: %s \n \n and question %s\n \n and Documents %s- \n\n and Final response %s \n\n",
                     prompt, question, docs, final_response)
        logger.debug("Query LLM with prompt: %s ",prompt)
        logger.debug("Query LLM with Question: %s ",question)
        logger.debug("Query LLM with Document: %s ",docs)
        formatted_prompt = prompt.format(context=docs, question=question, final_response=final_response     )
        logger.debug("Query LLM with formatted_prompt: %s ",formatted_prompt)
        response = self.llm.chat_completion(prompt=formatted_prompt)
        logger.debug("Generated response: %s", response)
        logger.info("Generate method complete.")
        return {"messages": [response]}
