import json
from typing import List, Dict


class PromptService:
    """
    Servicio encargado de cargar prompts desde un archivo JSON.
    """

    def __init__(self, prompts_file: str):
        self.prompts_file = prompts_file

    def load_prompts(self) -> List[Dict[str, str]]:
        with open(self.prompts_file, "r", encoding="utf-8") as file:
            prompts = json.load(file)

        if not isinstance(prompts, list):
            raise ValueError("El archivo de prompts debe contener una lista de objetos")

        for item in prompts:
            if "name" not in item or "prompt" not in item:
                raise ValueError("Cada prompt debe tener las llaves 'name' y 'prompt'")

        return prompts
    
    def build_refinement_prompt(self, original_prompt: str, user_prompt: str) -> str:
        """
        Combina el prompt original con instrucciones adicionales del usuario.
        El prompt del usuario tiene prioridad.
        """
        if not user_prompt:
            return original_prompt

        return f"""
{user_prompt}

IMPORTANT: Respect all the following base instructions:
{original_prompt}
""".strip()