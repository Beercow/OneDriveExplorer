"""OneDriveExplorer tree population with explicit lazy dependencies."""


class TreeBuilder:
    def __init__(self, dependencies):
        self._dependencies = dependencies

    def _get(self, name):
        return self._dependencies[name]()

    @staticmethod
    def _uses_gray_cloud(account):
        account_name = str(account or "")
        return account_name == "Personal" or account_name.startswith("Consumer")

    def _count_nodes(self, d, include_root=False):
        """Count Treeview insertions so tree rendering can report real progress."""
        total = 1 if include_root and 'Name' in d else 0

        for c in d.get('Data', []):
            if 'Children' in c:
                total += 1 + len(c['Children'])
            else:
                total += 1 + self._count_nodes(c)

        total += len(d.get('Files', []))

        for c in d.get('Folders', []):
            total += 1 + self._count_nodes(c)

        for c in d.get('Scope', []):
            for b in c.get('Links', []):
                total += 1 + self._count_nodes(b)

        return total

    def _tick(self, tracker):
        tracker['count'] += 1
        total = tracker['total']
        if total <= 0:
            return

        percent = int(100.0 * tracker['count'] / total)
        if percent == tracker['percent'] and tracker['count'] != total:
            return
        tracker['percent'] = percent

        try:
            progress = self._get('progress')
        except (KeyError, TypeError):
            progress = None
        if progress is not None:
            progress.progress_now(
                total,
                tracker['count'],
                'Building tree. Please wait....',
            )

    def parent_child(self, d, parent_id=None, account=False, _tracker=None):
        tv, root_drive_img, del_img, file_del_img, file_items, tenant_sync_img, od_p_folder_img, od_folder_img, not_sync_file_img, not_link_file_img, file_img, folder_type, folder_color, dir_img, sync_img, not_sync_img, not_link_img, unknown_img, CreateImage, s_image, vault_closed_img, link_img, vault_open_img, fus, file_usage_frame = (self._get(name) for name in ('tv', 'root_drive_img', 'del_img', 'file_del_img', 'file_items', 'tenant_sync_img', 'od_p_folder_img', 'od_folder_img', 'not_sync_file_img', 'not_link_file_img', 'file_img', 'folder_type', 'folder_color', 'dir_img', 'sync_img', 'not_sync_img', 'not_link_img', 'unknown_img', 'CreateImage', 's_image', 'vault_closed_img', 'link_img', 'vault_open_img', 'fus', 'file_usage_frame'))

        if _tracker is None:
            total = max(1, self._count_nodes(d, include_root=parent_id is None))
            _tracker = {'total': total, 'count': 0, 'percent': -1}
            try:
                progress = self._get('progress')
            except (KeyError, TypeError):
                progress = None
            if progress is not None:
                progress.progress_now(total, 0, 'Building tree. Please wait....')

        if parent_id is None and d.get('Name'):
            parent_id = tv.insert(
                "",
                "end",
                image=root_drive_img,
                text=f" {d['Name']}",
                values=([f'{k}: {v}' for k, v in d.items() if 'Data' not in k and 'FileUsageSync' not in k]),
            )
            self._tick(_tracker)

        if 'Data' in d:
            for c in d['Data']:
                if 'Children' in c:
                    z = ('', '', '', '', '', '', '', '', '')
                    parent_id = tv.insert(
                        parent_id,
                        "end",
                        image=del_img,
                        text=' Deleted',
                        values=(z),
                        tags='red',
                    )
                    self._tick(_tracker)
                    for b in c['Children']:
                        w = (b['DeleteTimeStamp'], b['size'])
                        x = ('', '', '', '', '', '')
                        y = [f'{k}: {v}' for k, v in b.items() if 'DeleteTimeStamp' not in k and 'size' not in k]
                        z = w + tuple(y) + x
                        iid = tv.insert(
                            parent_id,
                            "end",
                            image=file_del_img,
                            text=f" {b['Name']}",
                            values=(z),
                            tags='red',
                        )
                        self._tick(_tracker)
                        parent = tv.parent(iid)
                        file_items[parent].append(iid)
                        tv.detach(iid)
                else:
                    w = ('', '')
                    x = ('', '', '')
                    y = [f'{k}: {v}' if v is not None else f'{k}: ' for k, v in c.items() if 'Files' not in k and 'Folders' not in k and 'Scope' not in k]
                    z = w + tuple(y) + x
                    c['scopeID'] = c.get('scopeID', c.get('mountId', ''))
                    if '+' in c['scopeID']:
                        image = tenant_sync_img
                    elif self._uses_gray_cloud(account):
                        image = od_p_folder_img
                    else:
                        image = od_folder_img
                    text = f" {c['MountPoint']}" if c['MountPoint'] != '' else f" {c['scopeID']}"
                    iid = tv.insert(parent_id, "end", image=image, text=text, values=(z))
                    self._tick(_tracker)
                    self.parent_child(c, iid, account, _tracker)

        if 'Files' in d:
            for c in d['Files']:
                x = (c['lastChange'], c['size'])
                y = [f'{k}: {v}' for k, v in c.items() if 'lastChange' not in k and 'size' not in k]
                z = x + tuple(y)
                if c['fileStatus'] == 6:
                    image = not_sync_file_img
                elif c['fileStatus'] == 7:
                    image = not_link_file_img
                else:
                    image = file_img
                iid = tv.insert(parent_id, "end", image=image, text=f" {c['Name']}", values=(z))
                self._tick(_tracker)
                parent = tv.parent(iid)
                file_items[parent].append(iid)
                tv.detach(iid)

        if 'Folders' in d:
            for c in d['Folders']:
                folder_type.clear()
                x = ('', '')
                y = [f'{k}: {v}' for k, v in c.items() if 'Files' not in k and 'Folders' not in k and 'Scope' not in k]
                z = x + tuple(y)

                if 'folderColor' in c and c['folderColor'] in range(1, 16):
                    folder_type.append(folder_color.get(c['folderColor']))
                else:
                    folder_type.append(dir_img)
                if c['folderStatus'] == 9:
                    folder_type.append(sync_img)
                elif c['folderStatus'] == 10:
                    folder_type.append(not_sync_img)
                elif c['folderStatus'] == 11:
                    folder_type.append(not_link_img)
                elif c['folderStatus'] == 12:
                    folder_type.append(unknown_img)
                image_creator = CreateImage(folder_type, False, True, image_cache=s_image)
                image_sha1 = image_creator.sha1_digest
                iid = tv.insert(parent_id, 0, image=s_image[image_sha1], text=f" {c['Name']}", values=(z))
                self._tick(_tracker)
                self.parent_child(c, iid, account, _tracker)

        if 'Scope' in d:
            for c in d['Scope']:
                x = ('', '')
                y = [f'{k}: {v}' if v is not None else f'{k}: ' for k, v in c.items() if 'Links' not in k]

                for b in c['Links']:
                    w = [f'{k}: {v}' for k, v in b.items() if 'Files' not in k and 'Folders' not in k]
                    z = x + tuple(w) + tuple(y)

                    if c['shortcutItemIndex'] > 0:
                        image = vault_closed_img
                    else:
                        if 'folderColor' in b and b['folderColor'] in range(1, 16):
                            folder_type.append(folder_color.get(b['folderColor']))
                        else:
                            folder_type.append(dir_img)

                        if c['siteID'] == '' and '+' in c['scopeID']:
                            if b['folderStatus'] == 9:
                                folder_type.append(sync_img)
                            elif b['folderStatus'] == 10:
                                folder_type.append(not_sync_img)
                            elif b['folderStatus'] == 11:
                                folder_type.append(not_link_img)
                            elif b['folderStatus'] == 12:
                                folder_type.append(unknown_img)
                        else:
                            folder_type.append(link_img)

                        image_creator = CreateImage(folder_type, False, True, image_cache=s_image)
                        image_sha1 = image_creator.sha1_digest
                        image = s_image[image_sha1]

                    if ('Folders' in b or 'Files' in b) and str(image) == str(vault_closed_img):
                        image = vault_open_img

                    iid = tv.insert(parent_id, 0, image=image, text=f" {b['Name']}", values=(z))
                    self._tick(_tracker)
                    self.parent_child(b, iid, account, _tracker)

        if 'FileUsageSync' in d:
            if isinstance(d['FileUsageSync'], list):
                fus.load_data(d['FileUsageSync'])
                file_usage_frame.set_data(fus.df_data)
