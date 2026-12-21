import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Pagination from '@mui/material/Pagination';
import Skeleton from '@mui/material/Skeleton';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import { type ListSort, useDocuments } from '../../api/documents';
import { NavLink } from '../../components/NavLink';
import { ArticleList } from './ArticleList';

const PAGE_SIZE = 25;

type Props = {
  page: number;
  sort?: ListSort;
  onPageChange: (page: number) => void;
  feedId?: number;
};

export function ArticlesView({ page, sort, onPageChange, feedId }: Props) {
  const { data, error, isPending, isFetching, isPlaceholderData, refetch } = useDocuments({
    feed_id: feedId,
    sort,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  });

  // Also covers Retry before the first success: a query that never had data goes back to `pending` on refetch.
  if (isPending)
    return (
      <Stack spacing={2} role="status" aria-label="Loading articles">
        {[1, 2, 3, 4, 5].map((n) => (
          <Skeleton key={n} variant="rounded" height={72} />
        ))}
      </Stack>
    );
  if (error)
    return (
      <Alert
        severity="error"
        action={
          // Reached when a refetch fails after an earlier success: the query keeps its data and stays in `error`.
          <Button color="inherit" size="small" disabled={isFetching} onClick={() => refetch()}>
            {isFetching ? 'Retrying…' : 'Retry'}
          </Button>
        }
      >
        Couldn&apos;t load articles ({error.message})
      </Alert>
    );
  if (data.total === 0)
    return (
      <Typography color="text.secondary">No articles yet. Press Refresh to fetch your feeds.</Typography>
    );
  if (data.items.length === 0)
    return (
      <Typography color="text.secondary">
        This page is past the end of the list.{' '}
        <NavLink to="." search={(prev) => ({ ...prev, page: undefined })}>
          Go to the first page
        </NavLink>
      </Typography>
    );

  const pageCount = Math.ceil(data.total / PAGE_SIZE);
  return (
    <Stack spacing={2}>
      <ArticleList items={data.items} loading={isPlaceholderData} />
      {pageCount > 1 && (
        <Pagination
          count={pageCount}
          page={page}
          onChange={(_, p) => onPageChange(p)}
          sx={{ alignSelf: 'center' }}
        />
      )}
    </Stack>
  );
}
