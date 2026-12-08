import { useEffect, useState, type FormEvent } from 'react';
import { useApp, useThreadState } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import { plural, t } from '../../platform/i18n/es';
import { Button, Row, Sheet } from '../../platform/ui';
import { MOVE_SCANNED, chooseFolder, openPicker } from './actions';
import { isUncategorized } from './model';
import { chatSlice } from './reducer';

export function FolderPicker() {
  const app = useApp();
  const picker = chatSlice(useThreadState()).picker;
  const [name, setName] = useState('');
  useEffect(
    () =>
      app.commands.register(MOVE_SCANNED, (arg) => {
        const scanIds = (arg as { scanIds?: string[] } | undefined)?.scanIds ?? [];
        if (scanIds.length > 0) void openPicker(app, scanIds);
      }),
    [app],
  );
  if (!picker) return null;
  const working = picker.status === 'working';

  const create = (event: FormEvent) => {
    event.preventDefault();
    const value = name.trim();
    if (value) void chooseFolder(app, value, true);
  };

  return (
    <Sheet
      title={t('folders.title')}
      closeLabel={t('folders.close')}
      onClose={() => app.dispatch({ type: 'chat/pickerClose' })}
    >
      {picker.status === 'loading' ? (
        <p role="status" className="px-2 py-3 text-muted">
          {t('folders.loading')}
        </p>
      ) : null}
      {picker.errorCode ? (
        <p role="alert" className="px-2 py-2 text-sm text-danger">
          {t(errorText(picker.errorCode))}
        </p>
      ) : null}
      <ul className="flex flex-col gap-1">
        {picker.folders.map((folder) => (
          <li key={folder.folder_id}>
            <Row onClick={working ? undefined : () => void chooseFolder(app, folder.name, false)}>
              <span className="flex-1">
                {isUncategorized(folder.name, folder.folder_id) ? t('folders.uncategorized') : folder.name}
              </span>
              <span className="text-sm text-muted">{plural('folders.count', folder.count ?? 0)}</span>
            </Row>
          </li>
        ))}
      </ul>
      <form onSubmit={create} className="mt-3 flex flex-col gap-2 px-2 pb-2">
        <label className="text-sm text-muted" htmlFor="new-folder">
          {t('folders.new')}
        </label>
        <div className="flex gap-2">
          <input
            id="new-folder"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder={t('folders.newPlaceholder')}
            className="min-h-touch min-w-0 flex-1 rounded-card border border-line bg-bg px-3 text-base text-text placeholder:text-faint"
          />
          <Button type="submit" variant="primary" disabled={!name.trim() || working}>
            {t('folders.create')}
          </Button>
        </div>
      </form>
    </Sheet>
  );
}
