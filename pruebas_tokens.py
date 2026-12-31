import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import local
import perfiles as prefs


class Tokens(unittest.TestCase):
    def setUp(self):
        prefs.iniciar(prefs.Config())
        self.addCleanup(prefs.iniciar, prefs.Config())

    def test_configuracion_anterior_y_nueva(self):
        with tempfile.TemporaryDirectory() as carpeta:
            p = Path(carpeta) / "perfiles.json"
            base = dict(version=1, nombre="Lumbre", modelo=prefs.VISION, perfiles={})
            p.write_text(json.dumps(base), encoding="utf-8")
            self.assertEqual(prefs.cargar(p).contexto_tokens, 8192)
            base.update(contexto_tokens=16384, respuesta_tokens=2048)
            p.write_text(json.dumps(base), encoding="utf-8")
            self.assertEqual(prefs.cargar(p).respuesta_tokens, 2048)
            base.update(respuesta_tokens=16384)
            p.write_text(json.dumps(base), encoding="utf-8")
            with self.assertRaises(ValueError):
                prefs.cargar(p)

    def test_presupuesto_y_historial(self):
        prefs.iniciar(prefs.Config(contexto_tokens=4096, respuesta_tokens=512))
        with patch.object(local, "api") as api:
            post = api.return_value.__enter__.return_value.post
            post.return_value.raise_for_status.return_value.json.return_value = {
                "choices": [{"message": {"content": "Listo"}}]
            }
            self.assertEqual(local.preguntar("Responde", "Hola", [
                {"role": "user", "content": "tema previo"}
            ]), "Listo")
            body = post.call_args.kwargs["json"]
            self.assertEqual(body["max_tokens"], 512)
            self.assertIn("tema previo", [m["content"] for m in body["messages"]])
            local.preguntar("Responde", "Hola", limit=110)
            self.assertEqual(post.call_args.kwargs["json"]["max_tokens"], 110)
            with self.assertRaises(local.Aviso):
                local.preguntar("Responde", "a" * 5000)


if __name__ == "__main__":
    unittest.main()
