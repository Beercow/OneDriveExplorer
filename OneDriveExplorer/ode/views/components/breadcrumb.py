import ast
import colorsys
import tkinter as tk
from tkinter import ttk


class Breadcrumb(ttk.Frame):
    def __init__(self, parent, tv, root, style, clear_search):
        super().__init__(parent)

        self.tv = tv
        self.root = root
        self.style = style
        self.clear_search = clear_search

        self.my_list = []
        self.crumb_trail = []
        self.crumb_trail_index = -2
        self.crumb_length = 0
        self.update = True

        self.breadcrumb_viewer()
        self.update_theme()
        self.unbind_left()
        self.unbind_right()
        self.unbind_up()

    def breadcrumb_viewer(self):
        self.leftArrow = ttk.Label(
            self,
            text=" \u2B60 ",
            font=('', 14, 'bold'),
        )
        self.rightArrow = ttk.Label(
            self,
            text=" \u2B62 ",
            font=('', 14, 'bold'),
        )
        self.upArrow = ttk.Label(
            self,
            text=" \u2B61 ",
            font=('', 14, 'bold'),
        )
        self.crumb_frame = ttk.Frame(self)

        self.leftArrow.pack(side='left', anchor='w')
        self.rightArrow.pack(side='left', anchor='w')
        self.upArrow.pack(side='left', anchor='w')
        self.crumb_frame.pack(
            side='left',
            anchor='w',
            expand=True,
            fill='both',
        )

        self.leftArrow.config(
            style=f'{self.leftArrow.cget("text")}Hover.TLabel'
        )
        self.rightArrow.config(
            style=f'{self.rightArrow.cget("text")}Hover.TLabel'
        )
        self.upArrow.config(
            style=f'{self.upArrow.cget("text")}Hover.TLabel'
        )

        self.crumb_frame.bind(
            "<Configure>",
            lambda event: self.on_resize(event),
        )

    def unbind_left(self):
        self.leftArrow.config(state='disable')
        self.leftArrow.unbind("<Enter>")
        self.leftArrow.unbind("<Leave>")
        self.leftArrow.unbind("<Button-1>")

    def unbind_right(self):
        self.rightArrow.config(state='disable')
        self.rightArrow.unbind("<Enter>")
        self.rightArrow.unbind("<Leave>")
        self.rightArrow.unbind("<Button-1>")

    def unbind_up(self):
        self.upArrow.config(state='disable')
        self.upArrow.unbind("<Enter>")
        self.upArrow.unbind("<Leave>")
        self.upArrow.unbind("<Button-1>")

    def rebind_left(self):
        self.leftArrow.config(state='normal')
        self.leftArrow.bind(
            "<Enter>",
            lambda event, l=self.leftArrow.cget("text"):
            self.on_enter(event, l),
        )
        self.leftArrow.bind(
            "<Leave>",
            lambda event, l=self.leftArrow.cget("text"):
            self.on_leave(event, l),
        )
        self.leftArrow.bind("<Button-1>", self.crumb_left)

    def rebind_right(self):
        self.rightArrow.config(state='normal')
        self.rightArrow.bind(
            "<Enter>",
            lambda event, l=self.rightArrow.cget("text"):
            self.on_enter(event, l),
        )
        self.rightArrow.bind(
            "<Leave>",
            lambda event, l=self.rightArrow.cget("text"):
            self.on_leave(event, l),
        )
        self.rightArrow.bind("<Button-1>", self.crumb_right)

    def rebind_up(self):
        self.upArrow.config(state='normal')
        self.upArrow.bind(
            "<Enter>",
            lambda event, l=self.upArrow.cget("text"):
            self.on_enter(event, l),
        )
        self.upArrow.bind(
            "<Leave>",
            lambda event, l=self.upArrow.cget("text"):
            self.on_leave(event, l),
        )
        self.upArrow.bind("<Button-1>", self.up_one)

    def create_compact(self, i, my_list):
        my_list = my_list[:i + 1]
        option_dict = {}
        option_list = ['']

        for i, value in reversed(list(enumerate(my_list))):
            item_data = self.tv.item(value)
            option_dict[item_data['text'].split('\\')[-1]] = value

        for key in list(option_dict.keys()):
            option_list.append(key)

        variable = tk.StringVar()
        option_menu = ttk.OptionMenu(
            self.crumb_frame,
            variable,
            *option_list,
            command=lambda selected_option, dict_key=option_dict:
            self.on_option_selected(selected_option, dict_key),
        )
        option_menu.configure(style='no_label.TMenubutton')

        return option_menu

    def create_widgets(self):
        total_width = self.total_width
        widgets = []

        for i, value in reversed(list(enumerate(self.my_list))):
            if isinstance(value, tuple):
                continue

            option_dict = {}
            item_data = self.tv.item(value)
            option_dict[item_data['text'].split('\\')[-1]] = value

            for child in self.tv.get_children(value):
                option_dict[self.tv.item(child)['text']] = child

            option_list = list(option_dict.keys())
            variable = tk.StringVar()
            variable.set(option_list[0])

            option_menu = ttk.OptionMenu(
                self.crumb_frame,
                variable,
                *option_list,
                command=lambda selected_option, dict_key=option_dict:
                self.on_option_selected(selected_option, dict_key),
            )

            if len(option_list) == 1:
                option_menu.configure(style='no_button.TMenubutton')

            option_menu.bind(
                "<Button-1>",
                lambda event, combo=variable, dict_key=option_dict:
                self.on_left_click(event, combo, dict_key),
            )

            option_menu_width = option_menu.winfo_reqwidth()
            total_width += option_menu_width
            frame_width = self.winfo_width()

            if total_width > frame_width:
                option_menu.destroy()
                option_menu = self.create_compact(i, self.my_list)
                widgets.append(option_menu)
                break

            widgets.append(option_menu)

        self.crumb_length = total_width

        for widget in reversed(widgets):
            widget.pack(side='left', fill='y')

        widgets.clear()

    def clear(self):
        self.my_list = []
        self.crumb_trail = []
        self.crumb_trail_index = -1
        self.bindings()
        self.update_widgets()
        self.create_widgets()

    def bindings(self):
        if self.crumb_trail:
            self.rebind_left()

            if (
                len(self.crumb_trail) - 1 == self.crumb_trail_index
                or self.crumb_trail_index == -2
            ):
                self.on_leave('', self.rightArrow.cget("text"))
                self.unbind_right()
            else:
                self.rebind_right()
        else:
            self.on_leave('', self.leftArrow.cget("text"))
            self.unbind_left()
            self.on_leave('', self.rightArrow.cget("text"))
            self.unbind_right()

        if self.crumb_trail_index == -1:
            self.on_leave('', self.leftArrow.cget("text"))
            self.unbind_left()

        if self.my_list and self.my_list != [()]:
            self.rebind_up()
        else:
            self.on_leave('', self.upArrow.cget("text"))
            self.unbind_up()

    def disable_crumbs(self):
        for widget in self.winfo_children():
            if '!frame' in str(widget):
                for crumb in widget.winfo_children():
                    crumb.config(state='disable')

    def enable_crumbs(self):
        for widget in self.winfo_children():
            if '!frame' in str(widget):
                for crumb in widget.winfo_children():
                    crumb.config(state='normal')

    def append(self, value):
        if self.update:
            if self.crumb_trail_index != -2:
                del self.crumb_trail[self.crumb_trail_index:-1]

                if self.crumb_trail == [()]:
                    self.crumb_trail = []

                self.crumb_trail_index = -2

            try:
                if value != self.crumb_trail[-1]:
                    self.crumb_trail.append(value)
            except Exception:
                if value != ():
                    self.crumb_trail.append(value)

        self.find_parent_hierarchy(value)
        self.bindings()
        self.update_widgets()
        self.create_widgets()
        self.update = True

    def update_widgets(self):
        for widget in self.winfo_children():
            if '!frame' in str(widget):
                for crumb in widget.winfo_children():
                    crumb.destroy()

    def find_parent_hierarchy(self, item):
        self.my_list.clear()
        parent_item = self.tv.parent(item)
        self.my_list = [item]

        while parent_item:
            self.my_list.insert(0, parent_item)
            parent_item = self.tv.parent(parent_item)

    def on_option_selected(self, selected_option, option_dict):
        self.clear_search()
        self.find_parent_hierarchy(option_dict[selected_option])
        self.update_treeview(option_dict[selected_option])

    def update_treeview(self, cur_item):
        parent = self.tv.parent(cur_item)
        self.tv.selection_set(cur_item)
        self.tv.item(parent, open=True)

    def on_left_click(self, event, combo, option_dict):
        x, y, widget = event.x, event.y, event.widget
        elem = widget.identify(x, y)

        if str(widget.cget('state')) == 'disable':
            return

        if 'label' in elem:
            self.clear_search()
            selected_option = combo.get()
            self.update_widgets()
            self.find_parent_hierarchy(option_dict[selected_option])
            self.update_treeview(option_dict[selected_option])

    def on_enter(self, event, label):
        hover_color = self.change_color(
            self.default_background_color,
            0.3,
        )
        self.style.configure(
            f'{label}Hover.TLabel',
            background=hover_color,
            foreground='black',
        )

    def on_leave(self, event, label):
        if self.default_foreground_color == '':
            self.default_foreground_color = 'black'

        self.style.configure(
            f'{label}Hover.TLabel',
            background=self.default_background_color,
            foreground=self.default_foreground_color,
        )

    def on_resize(self, event):
        self.update_widgets()
        self.create_widgets()

    def up_one(self, event):
        try:
            move_up = self.my_list[-2]
        except IndexError:
            move_up = ''

        self.find_parent_hierarchy(move_up)
        self.update_treeview(move_up)

    def crumb_left(self, event):
        self.update = False

        if self.crumb_trail_index == 0:
            self.update_treeview('')
            self.crumb_trail_index += -1
            return

        elif self.crumb_trail_index == -1:
            self.update_treeview('')
            return

        elif self.crumb_trail_index == -2:
            self.crumb_trail_index = len(self.crumb_trail) - 2

            if self.crumb_trail_index == -1:
                self.update_treeview('')
                return

        else:
            self.crumb_trail_index += -1

        self.update_treeview(
            self.crumb_trail[self.crumb_trail_index]
        )

    def crumb_right(self, event):
        self.update = False

        if self.crumb_trail_index < len(self.crumb_trail) - 1:
            self.crumb_trail_index += 1

        self.update_treeview(
            self.crumb_trail[self.crumb_trail_index]
        )

    def change_color(
        self,
        hex_color,
        saturation_factor=0.2,
        brightness_factor=-0.2,
        lighten=True,
    ):
        hex_color = str(hex_color).lstrip('#')

        try:
            sbf_rgb = self.root.winfo_rgb(hex_color)
            hex_color = "{:02X}{:02X}{:02X}".format(
                sbf_rgb[0] // 256,
                sbf_rgb[1] // 256,
                sbf_rgb[2] // 256,
            )
        except Exception:
            pass

        rgb = tuple(
            int(hex_color[i:i + 2], 16)
            for i in (0, 2, 4)
        )

        hls = colorsys.rgb_to_hls(
            *[c / 255.0 for c in rgb]
        )

        if lighten:
            change_hls = (
                hls[0],
                min(1, hls[1] + saturation_factor),
                hls[2],
            )
        else:
            change_hls = (
                hls[0],
                max(0, hls[1] - saturation_factor),
                max(0, hls[2] + brightness_factor),
            )

        change_rgb = tuple(
            int(c * 255)
            for c in colorsys.hls_to_rgb(*change_hls)
        )

        return "#{:02X}{:02X}{:02X}".format(*change_rgb)

    def iter_layout(self, layout, ind=True):
        """Recursively prints the layout children."""
        elements = ''

        for element, child in layout:
            if 'indicator' in element and ind is True:
                continue

            if 'label' in element and ind is False:
                continue

            elements += f"('{element}', {{"

            for key, value in child.items():
                if isinstance(value, str):
                    elements += f"'{key}': '{value}', "
                else:
                    elements += f"'{key}': ["
                    elements += self.iter_layout(value, ind=ind)
                    elements += ']'

            elements += '})'

        return elements

    def update_theme(self):
        self.total_width = (
            self.leftArrow.winfo_reqwidth()
            + self.rightArrow.winfo_reqwidth()
            + self.upArrow.winfo_reqwidth()
        )

        layout = self.style.layout('TMenubutton')

        no_button = self.iter_layout(layout)
        no_button = (
            no_button
            .replace(")(", "), (")
            .replace(", }", "}")
            .replace(", 'children': []", "")
        )
        no_button = ast.literal_eval(no_button)

        no_label = self.iter_layout(layout, ind=False)
        no_label = (
            no_label
            .replace(")(", "), (")
            .replace(", }", "}")
            .replace(", 'children': []", "")
        )
        no_label = ast.literal_eval(no_label)

        self.default_background_color = (
            self.style.lookup('TLabel', 'background')
        )
        self.default_foreground_color = (
            self.style.lookup('TLabel', 'foreground')
        )

        try:
            self.style.layout(
                'no_button.TMenubutton',
                [no_button],
            )
        except Exception:
            self.style.layout(
                'no_button.TMenubutton',
                list(no_button),
            )

        try:
            self.style.layout(
                'no_label.TMenubutton',
                [no_label],
            )
        except Exception:
            self.style.layout(
                'no_label.TMenubutton',
                list(no_label),
            )

        self.leftArrow['background'] = ''
        self.leftArrow['foreground'] = ''
        self.rightArrow['background'] = ''
        self.rightArrow['foreground'] = ''
        self.upArrow['background'] = ''
        self.upArrow['foreground'] = ''
