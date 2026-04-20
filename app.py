import os
import re
import streamlit as st
import time

from gemini_service import GeminiService
from image_service import ImageService
from catalog_service import CatalogService
from prompt_service import PromptService
from dotenv import load_dotenv
load_dotenv()

PROMPTS_FILE = "prompts/catalog_prompts.json"
OUTPUT_DIR = "outputs/pruebanueva"


def parse_product_code(raw: str) -> str | None:
    """
    Acepta:
    - 106079 - 01
    - 106079-01
    - 106079-01 | 002

    Retorna:
    - 106079-01_002
    """

    if not raw:
        return None

    cleaned = raw.strip()

    # Caso con color
    pattern_full = r"^(\d{4,10})\s*-\s*(\d{1,3})\s*\|\s*(\d{1,3})$"
    match_full = re.match(pattern_full, cleaned)

    if match_full:
        ref = match_full.group(1)
        tipo = match_full.group(2).zfill(2)
        color = match_full.group(3).zfill(3)
        return f"{ref}-{tipo}_{color}"

    # Caso sin color (compatibilidad hacia atrás)
    pattern_simple = r"^(\d{4,10})\s*-\s*(\d{1,3})$"
    match_simple = re.match(pattern_simple, cleaned)

    if match_simple:
        ref = match_simple.group(1)
        tipo = match_simple.group(2).zfill(2)
        return f"{ref}-{tipo}"

    return None


def main():
    corregir = False
    st.set_page_config(page_title="Generador de Catálogos IA", layout="wide")
            
    if "uploader_key" not in st.session_state:
        st.session_state["uploader_key"] = 0
    st.title("Generador de Catálogos con IA")
    st.write(
        "Crea catálogos profesionales en minutos con IA. "
        "Ingresa el código del producto, sube el modelo y las prendas, y genera automáticamente cuatro imágenes (completo, frontal, posterior y close up). "
        "Ajusta resultados fácilmente sin repetir el proceso. "
        "Ideal para producir contenido visual consistente, atractivo y ahorrar tiempo."
    
    )

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        st.error("No se encontró la variable de entorno GEMINI_API_KEY.")
        st.stop()

    # ── Código de producto ──────────────────────────────────────────────────
    raw_code = st.text_input(
        "Código de producto (OBLIGATORIO)",
        placeholder="Ej: 106079-01 | 002",
        help="Formato esperado: REFERENCIA - TIPO | COLOR"
    )

    # ── Imágenes base ───────────────────────────────────────────────────────
    model_files = st.file_uploader(
        "Imagen de el/la modelo",
        type=["jpg", "jpeg", "png"],
        key=f"model_{st.session_state['uploader_key']}",
        accept_multiple_files=True
    )

    shirt_files = st.file_uploader(
        "Imagen(es) de prenda superior",
        type=["jpg", "jpeg", "png"],
        key=f"shirt_{st.session_state['uploader_key']}",
        accept_multiple_files=True
    )

    pants_files = st.file_uploader(
        "Imagen(es) de prenda inferior",
        type=["jpg", "jpeg", "png"],
        key=f"pants_{st.session_state['uploader_key']}",
        accept_multiple_files=True
    )

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Limpiar imágenes"):
            st.session_state["uploader_key"] += 1
            st.rerun()

    with col2:
        generar = st.button("Generar catálogo")

    st.divider()
    

    if generar:

        # ── Validaciones ────────────────────────────────────────────────────
        product_code = parse_product_code(raw_code)
        if not product_code:
            st.error(
                f"Código inválido: '{raw_code}'. "
                "Formato inválido. Usa: REFERENCIA-TIPO | COLOR (ej: 106079-01 | 002)."
            )
            st.stop()

        if not model_files:
            st.warning("Debes subir la imagen del modelo.")
            st.stop()

        # ── UI dinámica ─────────────────────────────────────────────────────
        status = st.empty()
        progress = st.progress(0)
        time_placeholder = st.empty()
        start_time = time.time()

        try:
            status.info("Inicializando servicios...")
            progress.progress(10)

            gemini_service = GeminiService(api_key=api_key)
            image_service = ImageService(temp_dir=OUTPUT_DIR)
            catalog_service = CatalogService(gemini_service, image_service)
            prompt_service = PromptService(PROMPTS_FILE)

            status.info("Cargando prompts...")
            progress.progress(25)
            prompts = prompt_service.load_prompts()

            status.info("Procesando imágenes de entrada...")
            progress.progress(40)
            input_images = image_service.uploaded_files_to_payload(
                model_files + shirt_files + pants_files
            )

            status.info("Creando tu catálogo con IA, esto puede tomar unos segundos...")
            progress.progress(60)

            results = catalog_service.generate_catalog(
                input_images=input_images,
                prompts=prompts,
                output_dir=OUTPUT_DIR,
                product_code=product_code       # ← nuevo parámetro
            )

            for r, p in zip(results, prompts):
                r["prompt_name"] = p["name"]

            st.session_state["catalog_generated"] = True
            st.session_state["prompts"] = prompts
            st.session_state["input_images"] = input_images
            st.session_state["results"] = results

            progress.progress(90)
            elapsed = time.time() - start_time

            status.success("Catálogo generado correctamente")
            progress.progress(100)
            time_placeholder.info(f"⏱ Tiempo total de generación: {elapsed:.2f} segundos")

            successful_results = [r for r in results if r["status"] == "success"]
            failed_results    = [r for r in results if r["status"] == "error"]

        except Exception as e:
            status.error("Ocurrió un error durante la generación del catálogo")
            st.error(str(e))

    # ── Modo corrección persistente ─────────────────────────
    if st.session_state.get("catalog_generated"):

        st.divider()
        st.subheader("Corrección de imágenes")

        prompts = st.session_state["prompts"]

        selected_prompt_name = st.selectbox(
            "Selecciona la imagen que quieres corregir",
            options=[p["name"] for p in prompts]
        )

        selected_prompt = next(
            p for p in prompts if p["name"] == selected_prompt_name
        )

        user_prompt = st.text_area(
            "¿Qué deseas corregir?",
            placeholder="Ej: agregar logo, mejorar textura..."
        )

        if st.button("🎯 Corregir imagen"):

            product_code = parse_product_code(raw_code)
            if not product_code:
                st.error("Código inválido")
                st.stop()

            try:
                with st.spinner("Corrigiendo imagen..."):

                    gemini_service = GeminiService(api_key=api_key)
                    image_service = ImageService(temp_dir=OUTPUT_DIR)
                    catalog_service = CatalogService(gemini_service, image_service)

                    result = catalog_service.generate_single_image(
                        input_images=st.session_state["input_images"],
                        original_prompt=selected_prompt["prompt"],
                        user_prompt=user_prompt,
                        output_dir=OUTPUT_DIR,
                        product_code=product_code,
                        index=1
                    )

                    if result["status"] == "success":

                        # guardar el nombre del prompt dentro del result (CLAVE)
                        result["prompt_name"] = selected_prompt_name

                        # actualizar session_state correctamente
                        for i, r in enumerate(st.session_state["results"]):
                            if r.get("prompt_name") == selected_prompt_name:
                                st.session_state["results"][i] = result
                                break

                        st.rerun()

                    else:
                        st.error(result["error"])

            except Exception as e:
                st.error(f"Error en corrección: {str(e)}")

# ── Display persistente de resultados ───────────────────────────────────
    if st.session_state.get("results"):
        results = st.session_state["results"]
        successful_results = [r for r in results if r["status"] == "success"]
        failed_results     = [r for r in results if r["status"] == "error"]

        if successful_results:
            st.subheader("Imágenes generadas")
            cols = st.columns(2)
            for idx, result in enumerate(successful_results):
                with cols[idx % 2]:
                    st.image(
                        result["path"],
                        caption=f"{result['filename']}  —  {result['name']}",
                        use_container_width=True
                    )

        if failed_results:
            st.subheader("Errores encontrados")
            for result in failed_results:
                st.error(f"{result['name']}: {result['error']}")

        # ── Flujo de corrección independiente ───────────────────────────────
    
    if 'corregir' in locals() and corregir:

        product_code = parse_product_code(raw_code)
        if not product_code:
            st.error("Código inválido")
            st.stop()

        if not model_files:
            st.warning("Debes subir la imagen del modelo.")
            st.stop()

        try:
            with st.spinner("Corrigiendo imagen..."):

                gemini_service = GeminiService(api_key=api_key)
                image_service = ImageService(temp_dir=OUTPUT_DIR)
                catalog_service = CatalogService(gemini_service, image_service)
                prompt_service = PromptService(PROMPTS_FILE)

                input_images = image_service.uploaded_files_to_payload(
                    model_files + shirt_files + pants_files
                )

                result = catalog_service.generate_single_image(
                    input_images=input_images,
                    original_prompt=selected_prompt["prompt"],
                    user_prompt=user_prompt,
                    output_dir=OUTPUT_DIR,
                    product_code=product_code,
                    index=1
                )

                if result["status"] == "success":
                    st.subheader("Imagen corregida")
                    st.image(result["path"], use_container_width=True)
                else:
                    st.error(result["error"])
                    

        except Exception as e:
            st.error(f"Error en corrección: {str(e)}")
            
if __name__ == "__main__":
    main()