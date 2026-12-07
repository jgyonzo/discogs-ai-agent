import { useEffect, useRef, type ChangeEvent } from 'react';
import { useApp } from '../../platform/app-context';
import { t } from '../../platform/i18n/es';
import { CameraIcon, IconButton } from '../../platform/ui';
import { OPEN_CAMERA, startScan } from './actions';

/** The phone's own camera, one tap away. The input stays mounted so the
 *  session buttons and "Sacar otra foto" can open it too. */
export function CameraInput() {
  const app = useApp();
  const input = useRef<HTMLInputElement>(null);
  const retry = useRef(false);

  useEffect(
    () =>
      app.commands.register(OPEN_CAMERA, (arg) => {
        retry.current = Boolean((arg as { retry?: boolean } | undefined)?.retry);
        input.current?.click();
      }),
    [app],
  );

  const onChange = (event: ChangeEvent<HTMLInputElement>) => {
    const photo = event.target.files?.[0];
    event.target.value = ''; // the same photo can be chosen again
    if (photo) void startScan(app, photo, retry.current);
    retry.current = false;
  };

  return (
    <input
      ref={input}
      type="file"
      accept="image/*"
      capture="environment"
      onChange={onChange}
      data-testid="camera-input"
      className="hidden"
      tabIndex={-1}
      aria-hidden="true"
    />
  );
}

export function CameraAction() {
  const app = useApp();
  return (
    <IconButton label={t('scan.camera')} variant="accent" onClick={() => app.commands.run(OPEN_CAMERA)}>
      <CameraIcon />
    </IconButton>
  );
}
