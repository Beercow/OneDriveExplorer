"""Header widgets for email, meetings, and SharePoint records."""

import tkinter as tk
from tkinter import ttk

from .scrollbar import AutoScrollbar
from .tree import TreeViewWidget
from .utils import wrap

class EmailHeaderFrame(ttk.Frame):
    def __init__(self, master, *args, **kwargs):
        super().__init__(master, *args, **kwargs)

        style = ttk.Style()
        bg = style.lookup('TFrame', 'background')
        fg = style.lookup('TFrame', 'foreground')
        if not fg:
            fg = 'black'

        # Subject Label
        self.subject_label = ttk.Label(self, text="Subject: ", font=("Arial", 12, "bold"))
        self.subject_data = ttk.Label(self, font=("Arial", 12, "bold"))
        self.subject_label.grid(row=0, column=0, sticky="w", padx=5, pady=(5, 0))
        self.subject_data.grid(row=0, column=1, columnspan=2, sticky="w", pady=(5, 0))

        # ConversationId Label
        self.cId_label = ttk.Label(self, text="ConversationId: ", font=("Arial", 10, "bold"))
        self.cId_data = ttk.Label(self, font=("Arial", 11, "bold"))
        self.cId_label.grid(row=1, column=0, sticky="w", padx=5, pady=(5, 0))
        self.cId_data.grid(row=1, column=1, sticky="w", pady=(5, 0))

        # Sender Label
        self.sender_label = ttk.Label(self, text="From: ", font=("Arial", 10, "bold"))
        self.sender_data = ttk.Label(self, font=("Arial", 10, "bold"))
        self.sender_label.grid(row=2, column=0, sticky="w", padx=5)
        self.sender_data.grid(row=2, column=1, columnspan=2, sticky="w", pady=(5, 0))

        # "To" Recipients Label & Text Box
        self.to_label = ttk.Label(self, text="To:", font=("Arial", 10, "bold"))
        self.to_label.grid(row=3, column=0, sticky="nw", padx=5, pady=(5, 0))

        # Frame to contain text and scrollbar
        self.to_frame = ttk.Frame(self)
        self.to_frame.grid(row=3, column=1, sticky="w", padx=5, pady=(10, 0))

        # Create the scrollbar for "To" text
        self.to_scrollbar = AutoScrollbar(self.to_frame)

        # Create the "To" Text widget with yscrollcommand linked to the scrollbar
        self.to_text = tk.Text(
            self.to_frame,
            wrap="word",
            height=4,
            width=50,
            state="disabled",
            relief="flat",
            yscrollcommand=self.to_scrollbar.set
        )

        self.to_text.configure(
            background=bg,
            foreground=fg,
            selectbackground=bg,
            selectforeground=fg
        )

        # Configure the scrollbar to scroll the "To" Text widget
        self.to_scrollbar.config(command=self.to_text.yview)

        self.to_text.configure(background=bg, foreground=fg)

        # Pack the "To" Text widget and scrollbar inside the frame
        self.to_text.pack(side="left", fill="both", expand=True)
        self.to_scrollbar.pack(side="right", fill="y")

        # Date Label
        self.date = ttk.Label(self, font=("Arial", 10, "bold"))
        self.date.grid(row=3, column=2, sticky="nw", padx=5, pady=(10, 0))

        # "Cc" Recipients Label & Text Box (Only Created if Cc Exists)
        self.cc_label = None
        self.cc_text = None
        self.cc_frame = None
        self.cc_scrollbar = None

        # File Info Label (Initially Hidden)
        self.file_info_label = ttk.Label(self, font=("Arial", 10, "italic"), padding=5, relief="solid")

    def update_email(self, email_data, file_data):
        """Updates the email header based on the selected email."""
        self.subject_data.config(text=f"{email_data.get('Subject', 'N/A')}")
        self.cId_data.config(text=f"{email_data.get('ConversationId', 'N/A')}")
        self.sender_data.config(text=f"{email_data.get('SharedByDisplayName', 'N/A')} <{email_data.get('SharedBySmtp', 'N/A')}>\rAADID: {email_data.get('SharedByAadId', 'N/A')}")

        # Update "To" Recipients
        to_recipients = [p["DisplayName"] for p in email_data.get("Participants", []) if p["Type"] == "To"]
        to_text = "; ".join(to_recipients)

        self.to_text.config(state="normal")
        self.to_text.delete("1.0", "end")
        self.to_text.insert("1.0", to_text)
        self.to_text.config(state="disabled")

        # Update date
        self.date.config(text=email_data.get('SharedByTime', 'N/A'))

        # Handle "Cc" Recipients
        cc_recipients = [p["DisplayName"] for p in email_data.get("Participants", []) if p["Type"] == "Cc"]

        if cc_recipients:
            if not self.cc_label:
                self.cc_label = ttk.Label(self, text="Cc:", font=("Arial", 10, "bold"))
                self.cc_label.grid(row=4, column=0, sticky="nw", padx=5, pady=(5, 0))

            if not self.cc_text:
                style = ttk.Style()
                bg = style.lookup('TFrame', 'background')
                fg = style.lookup('TFrame', 'foreground')
                if not fg:
                    fg = 'black'

                # Create a frame to hold cc_text and the scrollbar
                self.cc_frame = ttk.Frame(self)
                self.cc_frame.grid(row=4, column=1, sticky="w", padx=5, pady=(10, 0))

                # Create the scrollbar for "Cc" Text
                self.cc_scrollbar = AutoScrollbar(self.cc_frame)

                # Create the "Cc" Text widget with yscrollcommand linked to the scrollbar
                self.cc_text = tk.Text(
                    self.cc_frame,
                    wrap="word",
                    height=4,
                    width=50,
                    state="disabled",
                    relief="flat",
                    yscrollcommand=self.cc_scrollbar.set
                )

                self.cc_text.configure(
                    background=bg,
                    foreground=fg,
                    selectbackground=bg,
                    selectforeground=fg
                )

                # Configure the scrollbar to scroll the "Cc" Text widget
                self.cc_scrollbar.config(command=self.cc_text.yview)

                self.cc_text.configure(background=bg, foreground=fg)

                # Pack the "Cc" Text widget and scrollbar inside the frame
                self.cc_text.pack(side="left", fill="both", expand=True)

            cc_text = "; ".join(cc_recipients)
            self.cc_text.config(state="normal")
            self.cc_text.delete("1.0", "end")
            self.cc_text.insert("1.0", cc_text)
            self.cc_text.config(state="disabled")

            file_info_row = 5  # Place after Cc

        else:
            # Remove Cc if it exists but is now empty
            if self.cc_label:
                self.cc_label.destroy()
                self.cc_label = None

            if self.cc_text:
                self.cc_text.destroy()
                self.cc_text = None

            if self.cc_frame:
                self.cc_frame.destroy()
                self.cc_frame = None

            if self.cc_scrollbar:
                self.cc_scrollbar.destroy()
                self.cc_scrollbar = None

            file_info_row = 4  # Place after To if Cc doesn't exist

        # Update file info label
        file_name = file_data.get("file.FileName", "Unknown File")
        file_size = file_data.get("file.FileSize", "Unknown Size")
        self.file_info_label.config(text=f"{file_name}\r{file_size} bytes")

        # Move the label dynamically
        self.file_info_label.grid(row=file_info_row, column=0, columnspan=2, sticky="w", padx=5, pady=(10, 15))

    def update_textbox_theme(self, bg, fg):
        """Updates the background color of all stored text boxes and frames."""
        self.to_text.configure(
            background=bg,
            foreground=fg,
            selectbackground=bg,
            selectforeground=fg
        )
        try:
            self.cc_text.configure(
                background=bg,
                foreground=fg,
                selectbackground=bg,
                selectforeground=fg
            )
        except Exception:
            pass

    def clear_email(self):
        self.subject_data.config(text='')
        self.cId_data.config(text='')
        self.sender_data.config(text='')
        self.date.config(text='')
        self.file_info_label.grid_forget()
        self.to_text.config(state='normal')
        self.to_text.delete('1.0', tk.END)
        self.to_text.config(state='disable')
        try:
            self.cc_text.config(state='normal')
            self.cc_text.delete('1.0', tk.END)
            self.cc_text.config(state='disable')
        except Exception:
            pass

class MeetingHeaderFrame(ttk.Frame):
    def __init__(self, master, *args, **kwargs):
        super().__init__(master, *args, **kwargs)

        self.subject_data = ttk.Label(self, font=("Arial", 12, "bold"))

        self.srh = ttk.Separator(self, orient='horizontal')

        self.icaluid_label = ttk.Label(self, text="ICalUid: ", font=("Arial", 10, "bold"))
        self.icaluid_data = ttk.Label(self, font=("Arial", 10, "bold"))

        self.cId_label = ttk.Label(self, text="ConversationId: ", font=("Arial", 10, "bold"))
        self.cId_data = ttk.Label(self, font=("Arial", 10, "bold"))

        self.meetingStartTime_label = ttk.Label(self, text="MeetingStartTime: ", font=("Arial", 10, "bold"))
        self.meetingStartTime_data = ttk.Label(self, font=("Arial", 10, "bold"))

        self.isRecurring_label = ttk.Label(self, text="isRecurring: ", font=("Arial", 10, "bold"))
        self.isRecurring_data = ttk.Label(self, font=("Arial", 10, "bold"))

        self.srh2 = ttk.Separator(self, orient='horizontal')

        self.file_info_label = ttk.Label(self, font=("Arial", 10, "italic"), padding=5, relief="solid")

        self.file_info_frame = ttk.Frame(self)

        self.displayName_label = ttk.Label(self.file_info_frame, text="SharedByDisplayName: ", font=("Arial", 10, "bold"))
        self.displayName_data = ttk.Label(self.file_info_frame, font=("Arial", 10, "bold"))

        self.smtp_label = ttk.Label(self.file_info_frame, text="SharedBySmtp: ", font=("Arial", 10, "bold"))
        self.smtp_data = ttk.Label(self.file_info_frame, font=("Arial", 10, "bold"))

        self.aadId_label = ttk.Label(self.file_info_frame, text="SharedByAadid: ", font=("Arial", 10, "bold"))
        self.aadId_data = ttk.Label(self.file_info_frame, font=("Arial", 10, "bold"))

        self.time_label = ttk.Label(self.file_info_frame, text="SharedByTime: ", font=("Arial", 10, "bold"))
        self.time_data = ttk.Label(self.file_info_frame, font=("Arial", 10, "bold"))

        self.subject_data.grid(row=0, column=0, columnspan=4, sticky="nw", pady=(5, 0))
        self.srh.grid(row=1, column=0, columnspan=4, sticky="ew")
        self.icaluid_label.grid(row=2, column=0, sticky="w", padx=5, pady=(5, 0))
        self.icaluid_data.grid(row=2, column=1, columnspan=3, sticky="w", padx=5, pady=(5, 0))
        self.cId_label.grid(row=3, column=0, sticky="w", padx=5, pady=(5, 0))
        self.cId_data.grid(row=3, column=1, columnspan=3, sticky="w", padx=5, pady=(5, 0))
        self.meetingStartTime_label.grid(row=4, column=0, sticky="w", padx=5, pady=(5, 0))
        self.meetingStartTime_data.grid(row=4, column=1, columnspan=3, sticky="w", padx=5, pady=(5, 0))
        self.isRecurring_label.grid(row=5, column=0, sticky="w", padx=5, pady=(5, 0))
        self.isRecurring_data.grid(row=5, column=1, columnspan=3, sticky="w", padx=5, pady=(5, 0))
        self.srh2.grid(row=6, column=0, columnspan=4, sticky="ew")
        self.file_info_frame.grid(row=7, column=2, sticky="w", pady=(10, 15))
        self.displayName_label.grid(row=0, column=0, sticky="w")
        self.displayName_data.grid(row=0, column=1, sticky="w")
        self.smtp_label.grid(row=1, column=0, sticky="w")
        self.smtp_data.grid(row=1, column=1, sticky="w")
        self.aadId_label.grid(row=2, column=0, sticky="w")
        self.aadId_data.grid(row=2, column=1, sticky="w")
        self.time_label.grid(row=3, column=0, sticky="w")
        self.time_data.grid(row=3, column=1, sticky="w")

    def update_meeting(self, meeting_data, file_data):
        self.subject_data.config(text=f"{meeting_data.get('Subject', 'N/A')}")
        self.icaluid_data.config(text=wrap(f"{meeting_data.get('ICalUid', 'N/A')}"))
        self.cId_data.config(text=f"{meeting_data.get('ConversationId', 'N/A')}")
        self.meetingStartTime_data.config(text=f"{meeting_data.get('MeetingStartTime', 'N/A')}")
        self.isRecurring_data.config(text=f"{meeting_data.get('isRecurring', 'N/A')}")

        # Update file info label
        file_name = file_data.get("file.FileName", "Unknown File")
        file_size = file_data.get("file.FileSize", "Unknown Size")
        self.file_info_label.config(text=f"{file_name}\r{file_size} bytes")

        # Move the label dynamically
        self.file_info_label.grid(row=7, column=0, columnspan=2, sticky="nw", padx=5, pady=(10, 15))

        self.displayName_data.config(text=f"{meeting_data.get('SharedByDisplayName', 'N/A')}")
        self.smtp_data.config(text=f"{meeting_data.get('SharedBySmtp', 'N/A')}")
        self.aadId_data.config(text=f"{meeting_data.get('SharedByAadId', 'N/A')}")
        self.time_data.config(text=f"{meeting_data.get('SharedByTime', 'N/A')}")

    def clear_meeting(self):
        self.subject_data.config(text='')
        self.icaluid_data.config(text='')
        self.cId_data.config(text='')
        self.meetingStartTime_data.config(text='')
        self.isRecurring_data.config(text='')
        self.file_info_label.grid_forget()
        self.displayName_data.config(text='')
        self.smtp_data.config(text='')
        self.aadId_data.config(text='')
        self.time_data.config(text='')

class SPHeaderFrame(tk.PanedWindow):
    def __init__(self, master, *args, **kwargs):
        super().__init__(master, orient="vertical", *args, **kwargs)

        # Create the top pane that contains all the widgets
        self.top_pane = tk.Frame(self)
        self.bottom_pane = tk.Frame(self)  # Empty for now

        # Subject Label
        self.subject_data = ttk.Label(self.top_pane, font=("Arial", 12, "bold"))
        self.subject_data.pack(fill="x")

        # Frame to contain TreeView and scrollbar
        self.tree_frame = tk.Frame(self.top_pane)
        self.tree_frame.pack(fill="both", expand=True)
        self.tree_frame.grid_rowconfigure(0, weight=1)
        self.tree_frame.grid_columnconfigure(0, weight=1)

        # Scrollbar for TreeView
        self.tree_scrollbar = AutoScrollbar(self.tree_frame)

        # Treeview
        self.tree = ttk.Treeview(self.tree_frame, columns=("Name",), show="headings", yscrollcommand=self.tree_scrollbar.set)
        self.tree.heading("Name", text="Name", anchor="w")
        self.tree.column("Name", anchor="w", stretch=True)

        # Link scrollbar to TreeView
        self.tree_scrollbar.config(command=self.tree.yview)

        # Layout
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree_scrollbar.grid(row=0, column=1, sticky="ns")

        # Separator
        separator = ttk.Separator(self.tree_frame, orient="horizontal")
        separator.grid(row=1, column=0, columnspan=2, pady=(2, 0), sticky="ew")

        # Add other treeview but hide it initially
        self.o_file_treeview = TreeViewWidget(self.bottom_pane)
        self.o_file_treeview.pack(fill="both", expand=True)

        self.bottom_pane.grid_rowconfigure(0, weight=1)
        self.bottom_pane.grid_columnconfigure(0, weight=1)

        # Add the top pane with all widgets and an empty bottom pane
        self.add(self.top_pane)
        self.add(self.bottom_pane)  # Empty bottom pane

        # Adjust sash position to give more space to the top pane
        self.update_idletasks()
        self.sash_place(0, 0, 200)  # Adjust as needed

        self.o_file_treeview.tree.bind("<<TreeviewSelect>>", self.o_file_treeview.disable_selection)

    def build_tree(self, subject, file_name=None, index=None):
        self.subject_data.config(text=subject)
        if file_name:
            self.tree.insert("", "end", values=(file_name, index))

    def clear_sp(self):
        self.tree.delete(*self.tree.get_children())
