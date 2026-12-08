"""CStructData behavior for the CStruct browser."""

from collections.abc import Mapping


class CStructDataMixin:
    def disable_widgets(self):
        self.btn.configure(state="disabled")

        for entry in (
            self.entry1,
            self.entry2,
            self.entry3,
            self.entry4,
            self.entry5,
        ):
            entry.configure(state="disabled")

        self.plugin_list.configure(state="disabled")

    def _selected_record(self, index):
        """Return the selected CStruct row without relying on column order."""
        try:
            return self.df.iloc[int(index)]
        except (IndexError, TypeError, ValueError):
            return None

    @staticmethod
    def _record_functions(record):
        """Return a normalized iterable of function definitions for a row."""
        if record is None:
            return []

        functions = record.get("Functions", [])
        if isinstance(functions, Mapping):
            return [functions]
        if isinstance(functions, (list, tuple)):
            return functions
        return []

    @staticmethod
    def _display_value(value):
        return "" if value is None else str(value)

    def populate_plugin_list(self):
        if not self.df.empty:
            self.plugin_list.insert(
                "end",
                *(
                    "\u2008" + str(item)
                    for item in self.df.Code_File
                ),
            )

            self.plugin_list.select_set(0)
            self.selected_item(event=None)

    def selected_item(self, event):
        for i in self.plugin_list.curselection():
            record = self._selected_record(i)
            if record is None:
                continue

            self.function_list.delete(0, "end")

            for function in self._record_functions(record):
                if isinstance(function, Mapping):
                    function_name = function.get("Function", "")
                else:
                    function_name = str(function)

                if function_name:
                    self.function_list.insert(
                        "end",
                        f"\u2008{function_name}",
                    )

            entry_data = [
                record.get("Code_File", ""),
                record.get("Author", ""),
                record.get("Version", ""),
                record.get("Id", ""),
                record.get("Description", ""),
            ]

            entry_widgets = [
                self.entry1,
                self.entry2,
                self.entry3,
                self.entry4,
                self.entry5,
            ]

            for entry, data in zip(
                entry_widgets,
                entry_data,
            ):
                entry.configure(state="normal")
                entry.delete("1.0", "end")
                entry.insert("end", self._display_value(data))
                entry.configure(state="disabled")
