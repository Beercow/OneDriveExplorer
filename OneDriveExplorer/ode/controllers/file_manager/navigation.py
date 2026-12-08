"""File and folder pane population for OneDriveExplorer."""

import ast


class FileNavigation:
    def __init__(self, images, image_cache, file_items, create_image):
        self.images = images
        self.image_cache = image_cache
        self.file_items = file_items
        self.create_image = create_image

    def file_pane(self, manager):
        available_img = self.images["available_img"]
        excluded_img = self.images["excluded_img"]
        online_not_sync_img = self.images["online_not_sync_img"]
        online_not_link_img = self.images["online_not_link_img"]
        online_img = self.images["online_img"]
        online_sync_img = self.images["online_sync_img"]
        always_available_img = self.images["always_available_img"]
        available_offline_img = self.images["available_offline_img"]
        link_directory_img = self.images["link_directory_img"]
        online_link_img = self.images["online_link_img"]
        shared_img = self.images["shared_img"]
        locked_img = self.images["locked_img"]
        file_items = self.file_items
        s_image = self.image_cache
        CreateImage = self.create_image
        manager.status.clear()
        lock_list = ['AddListItems',
                     'EditListItems',
                     'DeleteListItems',
                     'DeleteVersions',
                     'ManageLists']

        image_mapping = {
            '2': available_img,
            '5': excluded_img,
            '6': online_not_sync_img,  # fileStatus
            '7': online_not_link_img,  # fileStatus
            '8': online_img,
            '9': online_sync_img,
            '10': online_not_sync_img,  # folderStatus
            '11': online_not_link_img  # folderStatus
        }

        ln_pin_state = {
            '0': available_img,
            '1': always_available_img
        }

        pin_state = {
            '0': online_img,
            '1': available_offline_img,
            '2': online_img
        }

        cur_item = manager.tv.selection()
        if len(cur_item) == 0:
            manager.tv2.delete(*manager.tv2.get_children())
            manager.tv3.delete(*manager.tv3.get_children())
            manager.breadcrumb_list.append(cur_item)
            return

        manager.breadcrumb_list.append(cur_item[0])

        for item in manager.tv2.get_children():
            manager.tv2.delete(item)

        for item in manager.tv3.get_children():
            manager.tv3.delete(item)

        for child in manager.tv.get_children(cur_item):
            item_data = manager.tv.item(child)
            image_key = item_data["image"][0]
            text = f' {item_data["text"]}'
            values = item_data["values"]
            tags = item_data["tags"][0] if item_data["tags"] else ''

            manager.tv2.insert("", "end", iid=child, image=image_key, text=text, values=values, tags=tags)

            folderStatus = next(
                (
                    item.split(' ')[1]
                    for item in values
                    if item.lower().startswith('folderstatus:') and len(item.split(' ')) > 1
                ),
                ''
            )

            fPinState = next(
                (
                    item.split(' ')[1]
                    for item in values
                    if item.lower().startswith('pinstate:') and len(item.split(' ', 1)) > 1
                ),
                ''
            )

            spoPermissions = next(
                (
                    ast.literal_eval(item.split('spoPermissions: ', 1)[1])
                    for item in values
                    if item.startswith('spoPermissions: ')
                ),
                ''
            )

            PermMask = next(
                (
                    item.split('PermMask: ', 1)[1]
                    for item in values
                    if item.startswith('PermMask: ')
                ),
                ''
            )

            if fPinState == '1':
                manager.status.append(pin_state.get(fPinState, online_img))
            elif folderStatus == '7':
                if image_key == str(link_directory_img):
                    manager.status.append(online_link_img)
                else:
                    manager.status.append(online_img)
            else:
                manager.status.append(image_mapping.get(folderStatus, online_img))

            sharedItemF = next(
                        (item.split(' ')[1] for item in values if 'shareditem:' in item.lower() and len(item.split(' ')) > 1), 
                        ''
                    )

            if sharedItemF == '1':
                manager.status.append(shared_img)

            if (not set(lock_list).intersection(spoPermissions)) and (str(tags) != 'red') or (PermMask == 'Read'):
                if len(spoPermissions) > 0 or PermMask == 'Read':
                    manager.status.append(locked_img)

            image_creator = CreateImage(manager.status, image_cache=s_image,)
            image_sha1 = image_creator.sha1_digest

            if not tags:
                tags = 1
            self.insert_into_treeview(manager, child, image_sha1, values, tags)
            manager.status.clear()

        try:
            if cur_item[0] in file_items:
                folderShared = next(
                    (item.split(' ')[1] for item in manager.tv.item(cur_item[0])["values"] if 'shareditem:' in item.lower() and len(item.split(' ')) > 1),
                    ''
                )

                for i in file_items[cur_item[0]]:
                    manager.status.clear()
                    item_data_i = manager.tv.item(i)
                    image_key_i = item_data_i["image"][0]
                    text_i = f' {item_data_i["text"]}'
                    values_i = item_data_i["values"]

                    if values_i[0] == '':
                        # Find the item containing 'notificationtime:' and perform the operations
                        notification_time_item = next((value for value in values_i if 'notificationtime:' in value.lower()), '')

                        values_i[0] = notification_time_item[18:]
                        index = values_i.index(notification_time_item)
                        values_i[index] = 'DeleteTimeStamp: '

                    tags_i = item_data_i["tags"][0] if item_data_i["tags"] else ''

                    heading_text = ' Date_deleted' if tags_i else ' Date_modified'
                    manager.tv3.heading('Date_modified', text=heading_text, anchor='w')

                    manager.tv2.insert("", "end", iid=i, image=image_key_i, text=text_i, values=values_i, tags=tags_i)

                    fileStatus = next(
                        (
                            item.split(' ')[1]
                            for item in values_i
                            if (item.lower().startswith('filestatus:') or item.lower().startswith('inrecyclebin')) and len(item.split(' ')) > 1
                        ),
                        ''
                    )

                    hydrationType = next(
                        (
                            item.split(' ')[1]
                            for item in values_i
                            if item.lower().startswith('lasthydrationtype:') and len(item.split(' ')) > 1
                        ),
                        ''
                    )

                    lastKnownPinState = next(
                        (
                            item.split(' ')[1]
                            for item in values_i
                            if item.lower().startswith('lastknownpinstate:') and len(item.split(' ')) > 1
                        ),
                        ''
                    )

                    pinState = next(
                        (
                            item.split(' ')[1]
                            for item in values_i
                            if item.lower().startswith('pinstate:') and len(item.split(' ', 1)) > 1
                        ),
                        ''
                    )

                    spoPermissions_i = next(
                        (
                            ast.literal_eval(item.split('spoPermissions: ', 1)[1])
                            for item in values_i
                            if item.startswith('spoPermissions: ')
                        ),
                        ''
                    )

                    PermMask_i = next(
                        (
                            item.split('PermMask: ', 1)[1]
                            for item in values_i
                            if item.startswith('PermMask: ')
                        ),
                        ''
                    )

                    sharedItem = next(
                        (
                            item.split(' ')[1]
                            for item in values_i
                            if item.lower().startswith('shareditem:') and len(item.split(' ')) > 1
                        ),
                        ''
                    )

                    if lastKnownPinState in ['0', '1'] and fileStatus == '2':
                        manager.status.append(ln_pin_state.get(lastKnownPinState, online_img))
                    elif hydrationType.lower() == 'passive' and fileStatus == '2':
                        manager.status.append(always_available_img)
                    elif pinState == '1':
                        manager.status.append(pin_state.get(pinState, online_img))
                    else:
                        manager.status.append(image_mapping.get(fileStatus, online_img))

                    if sharedItem == '1' or folderShared == '1':
                        manager.status.append(shared_img)

                    if (not set(lock_list).intersection(spoPermissions_i) and str(tags_i) != 'red') or (PermMask_i == 'Read'):
                        if len(spoPermissions_i) > 0 or PermMask_i == 'Read':
                            manager.status.append(locked_img)

                    image_creator = CreateImage(manager.status, image_cache=s_image,)
                    image_sha1 = image_creator.sha1_digest

                    if not tags_i:
                        tags_i = 2
                    self.insert_into_treeview(manager, i, image_sha1, values_i, tags_i)

        except Exception:
            pass

        if manager.file:
            cur_item = manager.file
            manager.file = False
            self._focus_file_result(manager, cur_item)

        manager.parent.update_idletasks()

    def navigate_to_item(self, manager, item_id):
        """Navigate directly to a OneDrive folder or file from search.

        Search results live in a separate Treeview, so feeding their Tk event
        into the normal file-pane double-click handler is inherently brittle:
        that handler inspects the event widget's row values and relies on a
        later ``<<TreeviewSelect>>`` event to materialize the middle pane.

        Resolve the native OneDrive item explicitly instead.  Files are stored
        detached from the main folder tree in ``file_items``; select their
        owning folder, populate the file pane synchronously, then apply the
        exact file selection again at idle time after any queued folder
        selection event has finished rebuilding the pane.
        """
        if not item_id:
            return False

        file_parent = None
        for folder_iid, file_iids in self.file_items.items():
            try:
                if item_id in file_iids:
                    file_parent = folder_iid
                    break
            except TypeError:
                continue

        target_iid = file_parent or item_id
        try:
            if not manager.tv.exists(target_iid):
                return False
        except Exception:
            return False

        # Expand the ancestors so the owning folder is visible in the main
        # tree, then make that folder the active source for the middle pane.
        current = target_iid
        while current:
            try:
                parent = manager.tv.parent(current)
            except Exception:
                break
            if not parent:
                break
            try:
                manager.tv.item(parent, open=True)
            except Exception:
                pass
            current = parent

        try:
            manager.tv.selection_set(target_iid)
            manager.tv.focus(target_iid)
            manager.tv.see(target_iid)
        except Exception:
            return False

        # Do not use the legacy ``manager.file`` hand-off here.  Populate the
        # pane now so navigation also works when the folder was already
        # selected and Tk therefore emits no new selection event.
        manager.file = False
        self.file_pane(manager)

        if file_parent is None:
            return True

        # The selection_set above can queue <<TreeviewSelect>>, whose handler
        # calls file_pane() again and recreates tv2/tv3.  Select the file once
        # now and once at idle after that queued redraw.
        self._focus_file_result(manager, item_id)

        def refocus_after_folder_redraw():
            try:
                selection = manager.tv.selection()
                if not selection or selection[0] != file_parent:
                    return
            except Exception:
                return
            self._focus_file_result(manager, item_id)

        try:
            manager.parent.after_idle(refocus_after_folder_redraw)
        except Exception:
            refocus_after_folder_redraw()
        return True

    @staticmethod
    def _focus_file_result(manager, item_id):
        """Select, focus, and reveal a file reached from search navigation.

        Files are stored detached from the folder Treeview and are materialized
        into the synchronized file panes when their parent folder is selected.
        A search jump therefore must do more than select the parent folder: the
        exact file row must be selected and scrolled into view after the pane is
        populated.
        """
        selected = False
        for tree in (manager.tv2, manager.tv3):
            try:
                if not tree.exists(item_id):
                    continue
                tree.selection_set(item_id)
                tree.focus(item_id)
                tree.see(item_id)
                selected = True
            except Exception:
                continue

        if selected:
            try:
                manager.tv2.focus_set()
            except Exception:
                pass

    def insert_into_treeview(self, manager, iid, image_sha1, values, tags):
        s_image = self.image_cache
        creationDate = next((item.split(' ', 1)[1] for item in values if (item.lower().startswith('diskcreationtime:') or item.lower().startswith('created:')) and len(item.split(' ', 1)) > 1), '')
        accessDate = next((item.split(' ', 1)[1] for item in values if item.lower().startswith('disklastaccesstime:') and len(item.split(' ', 1)) > 1), '')
        modifiedDate = next((item.split(' ', 1)[1] for item in values if item.lower().startswith('lastchange:') and len(item.split(' ', 1)) > 1), values[0])

        new_values = [creationDate, accessDate, modifiedDate, values[1]]
        if iid:
            manager.tv3.insert("", "end", iid=iid, image=s_image[image_sha1], values=new_values, tags=tags)
        else:
            manager.tv3.insert("", "end", image=s_image[image_sha1], values=new_values, tags=tags)


