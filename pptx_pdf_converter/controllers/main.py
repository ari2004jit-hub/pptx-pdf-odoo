from odoo import http
from odoo.http import request
import os
import uuid
import tempfile
import subprocess


LIBREOFFICE_PATH = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
MAX_MB = 25  # change if you want


class PptxPdfConverter(http.Controller):

    @http.route("/pptx-to-pdf", type="http", auth="public", website=True, methods=["GET"])
    def pptx_page(self, **kw):
        return request.render("pptx_pdf_converter.website_template", {})

    @http.route(
        "/pptx-to-pdf/convert",
        type="http",
        auth="public",
        website=True,
        methods=["POST"],
        csrf=True,
    )
    def convert_pptx_to_pdf(self, **post):

        # ✅ Size limit (based on request Content-Length)
        length = request.httprequest.content_length
        if length and length > MAX_MB * 1024 * 1024:
            return request.render("pptx_pdf_converter.website_template", {
                "error": f"File too large. Maximum allowed is {MAX_MB} MB."
            })

        # ✅ Get uploaded file
        upload = request.httprequest.files.get("pptx_file")
        if not upload or not upload.filename:
            return request.render("pptx_pdf_converter.website_template", {
                "error": "No file uploaded. Please choose a .pptx file."
            })

        filename = upload.filename
        if not filename.lower().endswith(".pptx"):
            return request.render("pptx_pdf_converter.website_template", {
                "error": "Only .pptx files are allowed."
            })

        # ✅ Create temp folder
        temp_dir = tempfile.mkdtemp(prefix="pptx_pdf_")
        uid = str(uuid.uuid4())
        pptx_path = os.path.join(temp_dir, f"{uid}.pptx")
        pdf_path = os.path.join(temp_dir, f"{uid}.pdf")

        try:
            # ✅ Save upload safely (works in Odoo / werkzeug)
            with open(pptx_path, "wb") as f:
                f.write(upload.read())

            # ✅ Find soffice
            soffice = LIBREOFFICE_PATH if os.path.exists(LIBREOFFICE_PATH) else "soffice"

            # ✅ Convert
            result = subprocess.run(
                [
                    soffice,
                    "--headless",
                    "--nologo",
                    "--nolockcheck",
                    "--nodefault",
                    "--norestore",
                    "--convert-to", "pdf",
                    pptx_path,
                    "--outdir", temp_dir,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

            # ✅ Check conversion result
            if result.returncode != 0 or not os.path.exists(pdf_path):
                err = (result.stderr or result.stdout or "Unknown conversion error").strip()
                return request.render("pptx_pdf_converter.website_template", {
                    "error": f"Conversion failed: {err}"
                })

            # ✅ Read PDF bytes
            with open(pdf_path, "rb") as f:
                pdf_bytes = f.read()

            # ✅ Download filename = original name.pdf
            base = os.path.splitext(filename)[0]
            download_name = f"{base}.pdf"

            return request.make_response(
                pdf_bytes,
                headers=[
                    ("Content-Type", "application/pdf"),
                    ("Content-Disposition", f'attachment; filename="{download_name}"'),
                ],
            )

        except Exception as e:
            # ✅ Proper catch-all error handling
            return request.render("pptx_pdf_converter.website_template", {
                "error": f"Server error: {str(e)}"
            })

        finally:
            # ✅ Cleanup
            try:
                for file in os.listdir(temp_dir):
                    os.remove(os.path.join(temp_dir, file))
                os.rmdir(temp_dir)
            except Exception:
                pass
