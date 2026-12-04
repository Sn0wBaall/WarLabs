"""Pruebas de lógica de la interfaz sin abrir una ventana ni necesitar Docker."""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

try:
    import WarLabs as gui
except ModuleNotFoundError as exc:
    if exc.name == "customtkinter":
        raise unittest.SkipTest("customtkinter no está instalado") from exc
    raise


class GuiTests(unittest.TestCase):
    def test_filtrar_labs_no_consulta_docker(self):
        app = MagicMock()
        app.labs = [SimpleNamespace(name="lab-01", desc="Práctica web",
                                    objective="Aprender", level="Fácil")]
        app.cards = []
        app.selected_card = None
        app._snap = {}
        app._status_ready = False
        app.search_var.get.return_value = ""
        app.nivel_var.get.return_value = "Todos"
        app.lab_scroll.winfo_children.return_value = []

        with patch.object(gui, "snapshot", side_effect=AssertionError("Docker en el hilo UI")), \
             patch.object(gui, "LabCard") as card, \
             patch.object(gui.ctk, "CTkLabel"), patch.object(gui.ctk, "CTkFont"):
            gui.WarLabsApp._populate_labs(app)
            app.search_var.get.return_value = "inexistente"
            gui.WarLabsApp._populate_labs(app)

        card.return_value.set_status.assert_called_once_with("unknown")
        self.assertEqual(2, app._update_global_status.call_count)

    def test_cerrar_consulta_estado_una_sola_vez(self):
        app = MagicMock()
        app.labs = [MagicMock(name="lab-01"), MagicMock(name="lab-02")]
        snap = {}

        with patch.object(gui, "snapshot", return_value=snap) as get_snapshot, \
             patch.object(gui, "container_status", return_value="stopped") as status:
            gui.WarLabsApp._on_close(app)

        get_snapshot.assert_called_once_with(force=True)
        self.assertEqual(2, status.call_count)
        self.assertTrue(all(call.args[1] is snap for call in status.call_args_list))
        app.destroy.assert_called_once()


if __name__ == "__main__":
    unittest.main()
