import assert from 'node:assert';

// Mock ticket items
const mockTickets = [
  { id: 1, status: 'open', is_overdue: false, sla_deadline: '2026-11-28T10:00:00Z' },
  { id: 2, status: 'in_progress', is_overdue: true, sla_deadline: '2026-11-27T10:00:00Z' },
  { id: 3, status: 'resolved', is_overdue: false, sla_deadline: '2026-11-27T08:00:00Z' },
  { id: 4, status: 'closed', is_overdue: false, sla_deadline: '2026-11-26T10:00:00Z' },
  { id: 5, status: 'open', is_overdue: true, sla_deadline: '2026-11-27T06:00:00Z' },
  { id: 6, status: 'in_progress', is_overdue: false, sla_deadline: '2026-11-29T10:00:00Z' },
];

function calculateDashboardSlaStats(tickets) {
  const activeTickets = tickets.filter(
    (t) => t.status === 'open' || t.status === 'in_progress'
  );
  const activeWithinSlaCount = activeTickets.filter((t) => !t.is_overdue).length;
  const activeOverdueCount = activeTickets.filter((t) => t.is_overdue).length;

  return {
    totalActive: activeTickets.length,
    activeWithinSlaCount,
    activeOverdueCount,
  };
}

const stats = calculateDashboardSlaStats(mockTickets);

// Assertions
assert.strictEqual(stats.totalActive, 4, 'Total active should be 4 (2 open + 2 in_progress)');
assert.strictEqual(stats.activeWithinSlaCount, 2, 'Active within SLA should be 2');
assert.strictEqual(stats.activeOverdueCount, 2, 'Active overdue should be 2');

console.log('✓ Dashboard SLA summary calculations verified successfully:');
console.log('  Total active:', stats.totalActive);
console.log('  Active within SLA:', stats.activeWithinSlaCount);
console.log('  Active overdue:', stats.activeOverdueCount);
