from screens.base import Screen, grid
from widgets import CardSpec, IconButton, ToggleSwitch


class SettingsScreen(Screen):
    key = "settings"
    icon = "settings"
    title = "Settings"

    OPTIONS = [
        ("hide_small_cells", "Hide small-cell skills", "Leave out skills with too few adverts from regional charts and tables."),
        ("show_notices", "Show data notices", "Show the sample-data and placeholder banners in the header."),
        ("side_nav", "Side navigation on wide screens", "Put the navigation bar on the left when the window is wide."),
    ]

    def header_subtitle(self):
        return "Display options and data sources."

    def cards(self, area):
        g = grid(area, 2, 1, self.gap, col_weights=[1.2, 1])
        self.rects = {"options": g(0, 0), "about": g(1, 0)}
        return [CardSpec("st.options", self.rects["options"], hover=False), CardSpec("st.about", self.rects["about"], highlight=True, hover=False)]

    def draw(self, area):
        ui, pad, app = self.ui, self.pad, self.app
        x0, y0, x1, y1 = self.rects["options"]
        y = self.card_title(self.rects["options"], "Display") + ui.px(10)
        for key, label, help_text in self.OPTIONS:
            ui.text(x0 + pad, y, label, size="body", weight="medium")
            ui.text(x0 + pad, y + ui.px(26), help_text, size="small", fill="muted", width=(x1 - x0) * 0.7)
            ToggleSwitch(ui, x1 - pad - ui.px(52), y + ui.px(6), app.settings.get(key, False),
                         lambda v, k=key: app.set_setting(k, v), tag=f"set:{key}")
            y += ui.px(86)
        ui.text(x0 + pad, y + ui.px(10), "Reload data from the component output folders", size="body", weight="medium")
        IconButton(ui, x1 - pad - ui.px(26), y + ui.px(22), "refresh-cw", app.reload, size=50, tag="set:reload")

        x0, y0, x1, y1 = self.rects["about"]
        y = self.card_title(self.rects["about"], "About this dashboard", dark=True)
        lines = [
            ("Version", app.cfg["version"]),
            ("Gap results", str(app.data["gap_dir"])),
            ("Validation output", str(app.out_dir)),
            ("Governance files", str(app.gov_dir)),
            ("Font", ui.families["regular"]),
            ("Interface scale", f"{ui.S:.2f}×"),
            ("Icons", "Lucide (ISC licence)"),
        ]
        for label, value in lines:
            ui.text(x0 + pad, y, label, size="small", fill="highlight_muted")
            ui.text(x0 + pad, y + ui.px(20), value, size="label", fill="highlight_text", width=x1 - x0 - pad * 2)
            y += ui.px(62)
