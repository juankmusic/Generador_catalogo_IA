from google import genai
from google.genai import types


class GeminiService:
    """
    Servicio encargado de comunicarse con Gemini para generar imágenes.
    Reutiliza la lógica actual, pero la adapta para aceptar archivos con mime type real
    y para extraer la imagen generada desde la respuesta.
    """

    def __init__(self, api_key: str):
        self.client = genai.Client(api_key=api_key)
        self.model = "models/gemini-3.1-flash-image-preview"

    def generate_image(self, prompt: str, images: list[dict]):
        """
        Genera una imagen usando Gemini.

        Parámetros:
        - prompt: texto que describe cómo generar la imagen
        - images: lista de diccionarios con:
            {
                "data": bytes,
                "mime_type": "image/jpeg" o "image/png"
            }

        Retorna:
        - response completo de Gemini
        """

        contents = []

        for img in images:
            contents.append(
                types.Part.from_bytes(
                    data=img["data"],
                    mime_type=img["mime_type"]
                )
            )

        contents.append(prompt)

        response = self.client.models.generate_content(
            model=self.model,
            contents=contents
        )

        return response

    def extract_image_bytes(self, response) -> bytes:
        """
        Extrae los bytes de la primera imagen válida que devuelva Gemini.

        Retorna:
        - bytes de la imagen generada

        Lanza error si Gemini no devuelve imagen.
        """
        try:
            for candidate in response.candidates:
                if not getattr(candidate, "content", None):
                    continue

                parts = getattr(candidate.content, "parts", [])
                for part in parts:
                    inline_data = getattr(part, "inline_data", None)
                    if inline_data and getattr(inline_data, "data", None):
                        return inline_data.data

            raise RuntimeError("Gemini no devolvió ninguna imagen válida.")

        except Exception as e:
            raise RuntimeError(f"Error extrayendo imagen desde la respuesta de Gemini: {e}")