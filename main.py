from pathlib import Path
from dataclasses import dataclass
from pdf2image import convert_from_path
import easyocr
import numpy as np
import re
import os
import json
import logging
from PIL import Image
from datetime import datetime


@dataclass
class DatosFactura:
    """Clase para almacenar los datos extraídos de una factura."""
    numero_albaran: str = ""
    fecha: str = ""
    cliente: str = ""
    pagina_origen: int = 0

    def generar_nombre_archivo(self) -> str:
        """Genera un nombre de archivo: numeroalbaran_codigocliente_fecha.pdf"""
        if self.numero_albaran and self.cliente and self.fecha:
            return f"{self.numero_albaran}_{self.cliente}_{self.fecha}"
        elif self.numero_albaran:
            return f"{self.numero_albaran}_sincliente_sinfecha"
        else:
            return f"factura_pagina_{self.pagina_origen}"


class GestorFacturas:
    """Clase principal para gestionar el procesamiento de facturas PDF escaneadas."""

    def __init__(self,
                 carpeta_entrada: str = "data/input-facturas",
                 carpeta_salida: str = "data/output-facturas",
                 idiomas: list = None,
                 usar_gpu: bool = False):
        self.carpeta_entrada = Path(carpeta_entrada)
        self.carpeta_salida = Path(carpeta_salida)
        self.idiomas = idiomas or ['es', 'en']
        self.usar_gpu = usar_gpu

        ruta_local = Path(__file__).parent / "poppler-25.12.0" / "Library" / "bin"
        self.poppler_path = str(ruta_local) if ruta_local.exists() else None

        self.carpeta_salida.mkdir(parents=True, exist_ok=True)

        print("Inicializando EasyOCR...")
        self.reader = easyocr.Reader(self.idiomas, gpu=self.usar_gpu)
        print("EasyOCR inicializado correctamente.")

    def extraer_texto_ocr(self, imagen: Image.Image) -> str:
        imagen_np = np.array(imagen)
        resultado = self.reader.readtext(imagen_np, detail=0)
        return "\n".join(resultado)

    def extraer_datos_factura(self, texto: str, numero_pagina: int) -> DatosFactura:
        datos = DatosFactura(pagina_origen=numero_pagina)
        texto_normalizado = " ".join(texto.split())

        match_albaran = re.search(r"No\s*Albar[áa]n.*?(\d{8,})", texto_normalizado, re.IGNORECASE)
        if match_albaran:
            datos.numero_albaran = match_albaran.group(1)

        match_fecha = re.search(r"(\d{2}/\d{2}/\d{4})", texto_normalizado)
        if match_fecha:
            datos.fecha = match_fecha.group(1).replace('/', '-')

        match_cliente = re.search(
            r"Direcci[oó]n\s+de\s+Env[ií]o\s+del\s+Cliente\s+(\d+)",
            texto_normalizado,
            re.IGNORECASE
        )
        if match_cliente:
            datos.cliente = match_cliente.group(1)

        return datos

    def guardar_pagina_como_pdf(self, imagen: Image.Image, datos: DatosFactura) -> Path:
        nombre_archivo = datos.generar_nombre_archivo() + ".pdf"
        ruta_pdf = self.carpeta_salida / nombre_archivo

        if imagen.mode != 'RGB':
            imagen = imagen.convert('RGB')

        imagen.save(ruta_pdf, 'PDF', resolution=100.0)
        return ruta_pdf

    def procesar_pdf(self, nombre_archivo: str) -> list[DatosFactura]:
        ruta_pdf = self.carpeta_entrada / nombre_archivo

        if not ruta_pdf.exists():
            print(f"El archivo {ruta_pdf} no existe.")
            return []

        print(f"Archivo encontrado: {ruta_pdf}")
        print("Convirtiendo PDF a imágenes (dpi=150)...")
        paginas = convert_from_path(ruta_pdf, dpi=150, poppler_path=self.poppler_path)
        print(f"PDF convertido: {len(paginas)} páginas listas.")

        facturas_procesadas = []

        for i, pagina in enumerate(paginas, 1):
            print(f"--- Página {i}/{len(paginas)}: ejecutando OCR...")

            texto = self.extraer_texto_ocr(pagina)
            preview = texto[:300].replace('\n', ' ')
            print(f"Texto extraído (preview): {preview}...")

            datos = self.extraer_datos_factura(texto, i)
            print(
                f"Datos extraídos -> Albarán: {datos.numero_albaran or 'N/A'} | "
                f"Fecha: {datos.fecha or 'N/A'} | "
                f"Cliente: {datos.cliente or 'N/A'}"
            )

            ruta_guardada = self.guardar_pagina_como_pdf(pagina, datos)
            print(f"PDF guardado: {ruta_guardada.name}")

            facturas_procesadas.append(datos)

        print(f"RESUMEN: {len(facturas_procesadas)} facturas procesadas. Salida: {self.carpeta_salida}")
        self._guardar_indice(facturas_procesadas)

        # Eliminar el PDF original de la carpeta de entrada una vez procesado
        try:
            ruta_pdf.unlink()
            print(f"Archivo original eliminado: {ruta_pdf.name}")
        except Exception as e:
            log.warning(f"No se pudo eliminar el archivo original {ruta_pdf.name}: {e}")

        return facturas_procesadas

    def _guardar_indice(self, facturas_nuevas: list[DatosFactura]):
        ruta_indice = self.carpeta_salida / "indice_facturas.json"

        facturas_existentes = {}
        if ruta_indice.exists():
            try:
                with open(ruta_indice, 'r', encoding='utf-8') as f:
                    indice_actual = json.load(f)
                    for f_data in indice_actual.get('facturas', []):
                        facturas_existentes[f_data['archivo']] = f_data
            except Exception as e:
                log.warning(f"No se pudo leer el índice existente: {e}")

        for factura in facturas_nuevas:
            archivo = factura.generar_nombre_archivo() + ".pdf"
            facturas_existentes[archivo] = {
                'numero_albaran': factura.numero_albaran,
                'fecha': factura.fecha,
                'cliente': factura.cliente,
                'pagina_origen': factura.pagina_origen,
                'archivo': archivo
            }

        pdfs_en_carpeta = set(p.name for p in self.carpeta_salida.glob("*.pdf"))
        facturas_sincronizadas = {
            archivo: datos
            for archivo, datos in facturas_existentes.items()
            if archivo in pdfs_en_carpeta
        }

        indice = {
            'fecha_procesamiento': datetime.now().isoformat(),
            'total_facturas': len(facturas_sincronizadas),
            'facturas': list(facturas_sincronizadas.values())
        }

        with open(ruta_indice, 'w', encoding='utf-8') as f:
            json.dump(indice, f, ensure_ascii=False, indent=2)

        print(f"Índice actualizado: {len(facturas_sincronizadas)} facturas totales.")

    def procesar_todos_los_pdfs(self) -> list[DatosFactura]:
        pdfs_encontrados = list(self.carpeta_entrada.glob("*.pdf"))

        if not pdfs_encontrados:
            log.warning(f"No se encontraron archivos PDF en {self.carpeta_entrada}")
            return []

        print(f"Se encontraron {len(pdfs_encontrados)} archivo(s) PDF para procesar.")

        todas_las_facturas = []

        for idx, pdf_path in enumerate(pdfs_encontrados, 1):
            print(f"======= Procesando archivo {idx}/{len(pdfs_encontrados)}: {pdf_path.name} =======")
            facturas = self.procesar_pdf(pdf_path.name)
            todas_las_facturas.extend(facturas)

        print(f"PROCESO COMPLETADO - Archivos: {len(pdfs_encontrados)} | Facturas extraídas: {len(todas_las_facturas)}")
        return todas_las_facturas


# Ejecución principal
if __name__ == "__main__":
    carpeta_entrada = os.environ.get(
        "CARPETA_ENTRADA",
        "../../Users/ada/Desktop/ALBARANES"  # fallback local sin Docker
    )

    gestor = GestorFacturas(
        carpeta_entrada=carpeta_entrada,
        carpeta_salida="data/output-facturas",
        idiomas=['es', 'en'],
        usar_gpu=False
    )

    facturas = gestor.procesar_todos_los_pdfs()