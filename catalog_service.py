import os
from typing import List, Dict

from gemini_service import GeminiService
from image_service import ImageService


class CatalogService:
    """
    Orquesta la generación de catálogos.
    Cada imagen se guarda con el nombre definitivo desde el primer momento:
        {product_code}_{index}.png   →   106079-01_1.png
    """

    def __init__(self, gemini_service: GeminiService, image_service: ImageService):
        self.gemini_service = gemini_service
        self.image_service  = image_service

    def generate_catalog(
        self,
        input_images: List[dict],
        prompts: List[Dict[str, str]],
        output_dir: str,
        product_code: str,              # ← "106079-01"
    ) -> List[Dict[str, str]]:
        """
        Genera todas las imágenes del catálogo y las persiste con
        el naming definitivo basado en product_code e índice de prompt.

        Parámetros:
        - input_images : payload para Gemini
        - prompts      : lista de prompts del catálogo
        - output_dir   : carpeta de salida
        - product_code : código normalizado, ej. "106079-01"

        Retorna lista de resultados con status, path y filename.
        """
        os.makedirs(output_dir, exist_ok=True)
        results = []

        for index, prompt_item in enumerate(prompts, start=1):
            prompt_name = prompt_item["name"]
            prompt_text = prompt_item["prompt"]

            # Nombre final: 106079-01_1.png
            filename = f"{product_code}_{index}.png"

            try:
                response    = self.gemini_service.generate_image(
                    prompt=prompt_text,
                    images=input_images
                )
                image_bytes = self.gemini_service.extract_image_bytes(response)

                image_bytes = self.image_service.normalize_image_9_16_2k(image_bytes)
                
                output_path = self.image_service.save_image(
                    image_bytes=image_bytes,
                    output_dir=output_dir,
                    filename=filename           # ← nombre definitivo
                )

                results.append({
                    "index"   : index,
                    "name"    : prompt_name,
                    "prompt"  : prompt_text,
                    "filename": os.path.basename(output_path),
                    "path"    : output_path,
                    "status"  : "success",
                })

            except Exception as e:
                results.append({
                    "index"   : index,
                    "name"    : prompt_name,
                    "prompt"  : prompt_text,
                    "filename": filename,
                    "path"    : "",
                    "status"  : "error",
                    "error"   : str(e),
                })

        return results
    
    def generate_single_image(
        self,
        input_images: List[dict],
        original_prompt: str,
        user_prompt: str,
        output_dir: str,
        product_code: str,
        index: int
    ) -> Dict[str, str]:

        from prompt_service import PromptService

        os.makedirs(output_dir, exist_ok=True)

        prompt_service = PromptService("")
        final_prompt = prompt_service.build_refinement_prompt(
            original_prompt,
            user_prompt
        )

        filename = f"{product_code}_fix_{index}.png"

        try:
            response = self.gemini_service.generate_image(
                prompt=final_prompt,
                images=input_images
            )

            image_bytes = self.gemini_service.extract_image_bytes(response)
            image_bytes = self.image_service.normalize_image_9_16_2k(image_bytes)

            output_path = self.image_service.save_image(
                image_bytes=image_bytes,
                output_dir=output_dir,
                filename=filename
            )

            return {
                "name": "corregida",
                "prompt": final_prompt,
                "filename": filename,
                "path": output_path,
                "status": "success",
            }

        except Exception as e:
            return {
                "name": "corregida",
                "prompt": final_prompt,
                "filename": filename,
                "path": "",
                "status": "error",
                "error": str(e),
            }