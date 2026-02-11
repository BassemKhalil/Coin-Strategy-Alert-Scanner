import { useState, useMemo } from 'react';

/**
 * Hook for sorting table data by column.
 * Returns sorted data and props for making <th> headers clickable.
 *
 * Usage:
 *   const { sortedData, getSortProps, sortColumn, sortDirection } = useSortable(data, 'symbol', 'asc');
 *   <th {...getSortProps('symbol')}>Symbol</th>
 */
export function useSortable(data, defaultColumn = null, defaultDirection = 'asc') {
  const [sortColumn, setSortColumn] = useState(defaultColumn);
  const [sortDirection, setSortDirection] = useState(defaultDirection);

  const sortedData = useMemo(() => {
    if (!sortColumn || !data || data.length === 0) return data;

    return [...data].sort((a, b) => {
      let aVal = a[sortColumn];
      let bVal = b[sortColumn];

      // Handle null/undefined
      if (aVal == null && bVal == null) return 0;
      if (aVal == null) return 1;
      if (bVal == null) return -1;

      // Numeric comparison
      if (typeof aVal === 'number' && typeof bVal === 'number') {
        return sortDirection === 'asc' ? aVal - bVal : bVal - aVal;
      }

      // Boolean
      if (typeof aVal === 'boolean') {
        return sortDirection === 'asc' ? (aVal === bVal ? 0 : aVal ? -1 : 1) : (aVal === bVal ? 0 : aVal ? 1 : -1);
      }

      // String comparison
      aVal = String(aVal).toLowerCase();
      bVal = String(bVal).toLowerCase();
      if (aVal < bVal) return sortDirection === 'asc' ? -1 : 1;
      if (aVal > bVal) return sortDirection === 'asc' ? 1 : -1;
      return 0;
    });
  }, [data, sortColumn, sortDirection]);

  const getSortProps = (column) => ({
    onClick: () => {
      if (sortColumn === column) {
        setSortDirection(prev => prev === 'asc' ? 'desc' : 'asc');
      } else {
        setSortColumn(column);
        setSortDirection('asc');
      }
    },
    className: `sortable-th ${sortColumn === column ? `sorted-${sortDirection}` : ''}`,
    title: `Sort by this column`,
  });

  return { sortedData, getSortProps, sortColumn, sortDirection };
}
