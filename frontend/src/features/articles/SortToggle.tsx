import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import type { ListSort } from '../../api/documents';

type Props = { value?: ListSort; onChange: (sort: ListSort | undefined) => void };

export function SortToggle({ value, onChange }: Props) {
  return (
    <ToggleButtonGroup
      exclusive
      size="small"
      aria-label="Sort articles"
      value={value ?? 'newest'}
      // MUI passes null when the pressed button is clicked again: keep the current sort.
      onChange={(_, v: string | null) => v && onChange(v === 'priority' ? 'priority' : undefined)}
    >
      <ToggleButton value="newest">Newest</ToggleButton>
      <ToggleButton value="priority">Top</ToggleButton>
    </ToggleButtonGroup>
  );
}
