import { useState } from 'react';
import type { PlaylistBlock } from '../../platform/api/types';
import { discos, plural, t } from '../../platform/i18n/es';
import { Button, Card, LinkButton } from '../../platform/ui';

export const PARTS_FIRST = 3;

export function PlaylistCard({ block }: { block: PlaylistBlock }) {
  const links = block.links ?? [];
  const [open, setOpen] = useState(false);
  const visible = open ? links : links.slice(0, PARTS_FIRST);
  const skipped = (block.skipped ?? []).length;
  return (
    <div className="mt-2">
      <Card>
        <p className="font-semibold">{block.name || t('chat.playlist.fallbackName')}</p>
        <p className="text-sm text-muted">
          {t('chat.playlist.summary', {
            records: discos(block.record_count ?? 0),
            videos: plural('chat.playlist.videos', block.video_count ?? 0),
          })}
        </p>
        <div className="mt-2 flex flex-col gap-2">
          {visible.map((link, index) => (
            <LinkButton key={link.url} href={link.url} variant="primary" full>
              {links.length === 1
                ? t('chat.playlist.play')
                : t('chat.playlist.playPart', { n: index + 1 })}
            </LinkButton>
          ))}
          {visible.length < links.length ? (
            <Button full onClick={() => setOpen(true)}>
              {t('chat.playlist.allParts', { n: links.length })}
            </Button>
          ) : null}
        </div>
        {skipped > 0 ? (
          <p className="mt-2 text-sm text-muted">{plural('chat.playlist.skipped', skipped)}</p>
        ) : null}
        <p className="mt-1 text-xs text-faint">{t('chat.playlist.saveHint')}</p>
      </Card>
    </div>
  );
}
