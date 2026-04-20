import os
import uuid
import requests
from typing import List
from PIL import Image
from io import BytesIO


class ImageService:

    def __init__(self, temp_dir: str = "temp"):
        self.temp_dir = temp_dir
        os.makedirs(self.temp_dir, exist_ok=True)

        # =========================
        # 📐 CONFIG 9:16 2K
        # =========================
        self.TARGET_WIDTH = 1440
        self.TARGET_HEIGHT = 2560
        self.TARGET_RATIO = self.TARGET_WIDTH / self.TARGET_HEIGHT

    # =================================================
    # 📥 DESCARGA COMO BYTES (ÚNICO FLUJO PARA GEMINI)
    # =================================================
    def download_images_bytes(self, urls: List[str]) -> List[bytes]:

        images = []

        for url in urls:
            try:
                images.append(self._download_as_bytes(url))
            except Exception as e:
                print(f"⚠️ Error descargando {url}: {e}")

        if not images:
            raise RuntimeError("No se pudo descargar ninguna imagen válida")

        return images

    # -----------------------------
    # 🔽 DESCARGA ÚNICA
    # -----------------------------
    def _download_as_bytes(self, drive_url: str) -> bytes:

        file_id = self._extract_file_id(drive_url)
        download_url = f"https://drive.google.com/uc?export=download&id={file_id}"

        response = requests.get(download_url, timeout=20)

        if response.status_code != 200:
            raise RuntimeError(f"HTTP {response.status_code} al descargar {drive_url}")

        content_type = response.headers.get("Content-Type", "")

        if "image" not in content_type:
            raise ValueError(f"Archivo no es imagen válida: {drive_url}")

        return response.content

    # =================================================
    # 🔍 EXTRACCIÓN ID DRIVE
    # =================================================
    def _extract_file_id(self, url: str) -> str:

        url = url.strip()

        if "id=" in url:
            return url.split("id=")[-1].split("&")[0]

        if "/file/d/" in url:
            return url.split("/file/d/")[1].split("/")[0]

        if "uc?id=" in url:
            return url.split("uc?id=")[-1].split("&")[0]

        raise ValueError(f"URL de Drive inválida: {url}")

    # =================================================
    # 📤 OUTPUT SHEETS
    # =================================================
    def build_output_urls(self, paths: List[str]) -> str:
        return "|".join(paths)

    # =================================================
    # 💾 GUARDAR RESULTADO
    # =================================================
    def save_image(
        self,
        image_bytes: bytes,
        output_dir: str | None = None,
        filename: str | None = None,
    ) -> str:
        """
        Guarda image_bytes en disco.

        - Si se provee filename usa ese nombre (sin UUID).
        - Si el archivo ya existe agrega un sufijo numérico para no sobrescribir:
            106079-01_1.png → 106079-01_1_2.png → 106079-01_1_3.png …
        - Si no se provee filename genera uno con UUID (comportamiento legacy).
        """
        target_dir = output_dir or self.temp_dir
        os.makedirs(target_dir, exist_ok=True)

        if filename:
            base, ext = os.path.splitext(filename)
            candidate = os.path.join(target_dir, filename)
            counter   = 2
            while os.path.exists(candidate):
                candidate = os.path.join(target_dir, f"{base}_{counter}{ext}")
                counter  += 1
            path = candidate
        else:
            # Retrocompatibilidad: UUID cuando no se especifica nombre
            path = os.path.join(target_dir, f"{uuid.uuid4().hex}.png")

        with open(path, "wb") as f:
            f.write(image_bytes)

        return path

    # =================================================
    # 🚀 NUEVO: NORMALIZAR A 9:16 + 2K
    # =================================================
    def normalize_image_9_16_2k(self, image_bytes: bytes) -> bytes:
        """
        Fuerza relación 9:16 y redimensiona a 1440x2560 (2K vertical)
        sin afectar el resto del sistema.
        """

        img = Image.open(BytesIO(image_bytes))

        w, h = img.size
        current_ratio = w / h

        if current_ratio > self.TARGET_RATIO:
            new_w = int(h * self.TARGET_RATIO)
            left = (w - new_w) // 2
            img = img.crop((left, 0, left + new_w, h))

        elif current_ratio < self.TARGET_RATIO:
            new_h = int(w / self.TARGET_RATIO)
            top = (h - new_h) // 2
            img = img.crop((0, top, w, top + new_h))

        img = img.resize(
            (self.TARGET_WIDTH, self.TARGET_HEIGHT),
            Image.LANCZOS
        )

        buffer = BytesIO()
        img.save(buffer, format="PNG")

        return buffer.getvalue()

    # =================================================
    # 🆕 LEER ARCHIVOS SUBIDOS DESDE STREAMLIT
    # =================================================
    def uploaded_files_to_payload(self, uploaded_files) -> List[dict]:
        """
        Convierte archivos subidos desde Streamlit en el formato que espera GeminiService.

        Retorna una lista así:
        [
            {
                "data": bytes,
                "mime_type": "image/jpeg"
            }
        ]
        """

        images = []

        for uploaded_file in uploaded_files:
            try:
                file_bytes = uploaded_file.getvalue()
                mime_type = uploaded_file.type

                if not mime_type or not mime_type.startswith("image/"):
                    raise ValueError(f"El archivo {uploaded_file.name} no es una imagen válida")

                images.append({
                    "data": file_bytes,
                    "mime_type": mime_type
                })

            except Exception as e:
                print(f"⚠️ Error leyendo archivo subido {getattr(uploaded_file, 'name', 'sin_nombre')}: {e}")

        if not images:
            raise RuntimeError("No se pudo leer ninguna imagen subida válida")

        return images