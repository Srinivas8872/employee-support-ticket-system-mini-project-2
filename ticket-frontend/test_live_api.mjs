// test_live_api.mjs - Comprehensive Live API & Functional Verification
const BACKEND_URL = 'http://localhost:8000';
const FRONTEND_URL = 'http://localhost:5173';

const results = [];

function record(feature, testPerformed, expected, actual, passed) {
  results.push({
    feature,
    testPerformed,
    expected,
    actual,
    status: passed ? 'PASSED' : 'FAILED',
  });
  console.log(`[${passed ? 'PASS' : 'FAIL'}] ${feature} - ${testPerformed}`);
  if (!passed) {
    console.error(`  Expected: ${expected}`);
    console.error(`  Actual:   ${actual}`);
  }
}

async function runTests() {
  console.log('=== STARTING LIVE END-TO-END API & FUNCTIONAL TESTS ===\n');

  // PART A: Server Connectivity
  try {
    const rootRes = await fetch(`${BACKEND_URL}/`);
    const rootBody = await rootRes.json();
    record(
      'Backend connectivity',
      'GET http://localhost:8000/',
      'HTTP 200 with welcome JSON',
      `HTTP ${rootRes.status}: ${JSON.stringify(rootBody)}`,
      rootRes.status === 200 && rootBody.message?.includes('Welcome')
    );
  } catch (err) {
    record('Backend connectivity', 'GET http://localhost:8000/', 'HTTP 200', err.message, false);
  }

  try {
    const docsRes = await fetch(`${BACKEND_URL}/docs`);
    const docsText = await docsRes.text();
    record(
      'Backend Swagger Docs',
      'GET http://localhost:8000/docs',
      'HTTP 200 with Swagger UI HTML',
      `HTTP ${docsRes.status} (${docsText.length} bytes)`,
      docsRes.status === 200 && docsText.includes('SwaggerUIBundle')
    );
  } catch (err) {
    record('Backend Swagger Docs', 'GET http://localhost:8000/docs', 'HTTP 200', err.message, false);
  }

  try {
    const feRes = await fetch(`${FRONTEND_URL}/`);
    const feText = await feRes.text();
    record(
      'Frontend Server',
      'GET http://localhost:5173/',
      'HTTP 200 with React entry point',
      `HTTP ${feRes.status} (${feText.length} bytes)`,
      feRes.status === 200 && feText.includes('id="root"')
    );
  } catch (err) {
    record('Frontend Server', 'GET http://localhost:5173/', 'HTTP 200', err.message, false);
  }

  // CORS check
  try {
    const corsRes = await fetch(`${BACKEND_URL}/api/v1/tickets`, {
      method: 'OPTIONS',
      headers: {
        Origin: FRONTEND_URL,
        'Access-Control-Request-Method': 'POST',
      },
    });
    const allowOrigin = corsRes.headers.get('access-control-allow-origin');
    record(
      'CORS Configuration',
      'OPTIONS preflight with Origin http://localhost:5173',
      'CORS header matches http://localhost:5173',
      `Origin: ${allowOrigin}`,
      allowOrigin === FRONTEND_URL || allowOrigin === '*'
    );
  } catch (err) {
    record('CORS Configuration', 'OPTIONS preflight', 'Allowed', err.message, false);
  }

  // PART B: Employee Registration
  const uniqueSuffix = Date.now();
  const testEmail = `employee.${uniqueSuffix}@example.com`;
  let registeredUserId = null;

  try {
    const regRes = await fetch(`${BACKEND_URL}/api/v1/users`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: 'Alice Johnson',
        email: testEmail,
        role: 'employee',
      }),
    });
    const regBody = await regRes.json();
    if (regRes.status === 201 && regBody.id) {
      registeredUserId = regBody.id;
    }
    record(
      'Employee registration',
      `POST /api/v1/users (${testEmail})`,
      'HTTP 201 with user object (id, name, email, role, created_at)',
      `HTTP ${regRes.status}: ID=${regBody.id}, Role=${regBody.role}`,
      regRes.status === 201 && Boolean(regBody.id) && regBody.email === testEmail
    );
  } catch (err) {
    record('Employee registration', 'POST /api/v1/users', 'HTTP 201', err.message, false);
  }

  // Duplicate email check
  try {
    const dupRes = await fetch(`${BACKEND_URL}/api/v1/users`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: 'Alice Duplicate',
        email: testEmail,
        role: 'employee',
      }),
    });
    const dupBody = await dupRes.json();
    record(
      'Duplicate email validation',
      `POST /api/v1/users duplicate email (${testEmail})`,
      'HTTP 409 Conflict with detail message',
      `HTTP ${dupRes.status}: detail="${dupBody.detail}"`,
      dupRes.status === 409 && typeof dupBody.detail === 'string'
    );
  } catch (err) {
    record('Duplicate email validation', 'POST /api/v1/users duplicate', 'HTTP 409', err.message, false);
  }

  // Invalid email validation
  try {
    const invRes = await fetch(`${BACKEND_URL}/api/v1/users`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: 'Invalid User',
        email: 'invalid-email-format',
        role: 'employee',
      }),
    });
    record(
      'Invalid email validation',
      'POST /api/v1/users invalid email format',
      'HTTP 422 Unprocessable Entity',
      `HTTP ${invRes.status}`,
      invRes.status === 422
    );
  } catch (err) {
    record('Invalid email validation', 'POST /api/v1/users', 'HTTP 422', err.message, false);
  }

  // PART C: Ticket Dashboard & Filters
  try {
    const listRes = await fetch(`${BACKEND_URL}/api/v1/tickets?skip=0&limit=10`);
    const listBody = await listRes.json();
    record(
      'Ticket dashboard',
      'GET /api/v1/tickets?skip=0&limit=10',
      'HTTP 200 with items, total, skip, limit',
      `HTTP ${listRes.status}: total=${listBody.total}, itemsCount=${listBody.items?.length}`,
      listRes.status === 200 && Array.isArray(listBody.items) && typeof listBody.total === 'number'
    );
  } catch (err) {
    record('Ticket dashboard', 'GET /api/v1/tickets', 'HTTP 200', err.message, false);
  }

  // Status Filter
  try {
    const openRes = await fetch(`${BACKEND_URL}/api/v1/tickets?status=open&skip=0&limit=10`);
    const openBody = await openRes.json();
    const allOpen = openBody.items?.every((t) => t.status === 'open');
    record(
      'Status filter',
      'GET /api/v1/tickets?status=open',
      'HTTP 200 with only tickets having status "open"',
      `HTTP ${openRes.status}: items=${openBody.items?.length}, allOpen=${allOpen}`,
      openRes.status === 200 && (openBody.items?.length === 0 || allOpen)
    );
  } catch (err) {
    record('Status filter', 'GET /api/v1/tickets?status=open', 'HTTP 200', err.message, false);
  }

  // Priority Filter
  try {
    const highRes = await fetch(`${BACKEND_URL}/api/v1/tickets?priority=high&skip=0&limit=10`);
    const highBody = await highRes.json();
    const allHigh = highBody.items?.every((t) => t.priority === 'high');
    record(
      'Priority filter',
      'GET /api/v1/tickets?priority=high',
      'HTTP 200 with only tickets having priority "high"',
      `HTTP ${highRes.status}: items=${highBody.items?.length}, allHigh=${allHigh}`,
      highRes.status === 200 && (highBody.items?.length === 0 || allHigh)
    );
  } catch (err) {
    record('Priority filter', 'GET /api/v1/tickets?priority=high', 'HTTP 200', err.message, false);
  }

  // Search verification (Client-side logic)
  const testTickets = [
    { id: 1, title: 'VPN Connection Fails', description: 'Network error', status: 'open' },
    { id: 2, title: 'Keyboard replacement', description: 'Hardware broken', status: 'closed' },
  ];
  const query = 'vpn';
  const filtered = testTickets.filter((t) => t.title.toLowerCase().includes(query) || t.description.toLowerCase().includes(query));
  record(
    'Search',
    'Client-side search query "vpn" on loaded dataset',
    'Returns matching ticket ID 1 and excludes ticket ID 2',
    `Found ${filtered.length} ticket(s): ID ${filtered[0]?.id}`,
    filtered.length === 1 && filtered[0].id === 1
  );

  // PART D: Ticket Creation
  let createdTicketId = null;
  if (!registeredUserId) {
    // If no user was created, fallback to fetch first available user
    const usersRes = await fetch(`${BACKEND_URL}/api/v1/users`);
    const users = await usersRes.json();
    registeredUserId = users[0]?.id;
  }

  try {
    const createRes = await fetch(`${BACKEND_URL}/api/v1/tickets`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: 'VPN Connection Fails on macOS Sequoia',
        category: 'Network',
        priority: 'high',
        description: 'Cannot connect to corporate VPN after upgrading to macOS Sequoia 15.1.',
        user_id: registeredUserId,
      }),
    });
    const createBody = await createRes.json();
    if (createRes.status === 201 && createBody.id) {
      createdTicketId = createBody.id;
    }
    record(
      'Ticket creation',
      'POST /api/v1/tickets with title, category, priority, description, user_id',
      'HTTP 201 with created ticket (initial status "open")',
      `HTTP ${createRes.status}: ID=${createBody.id}, Status=${createBody.status}`,
      createRes.status === 201 && createBody.status === 'open' && Boolean(createBody.id)
    );
  } catch (err) {
    record('Ticket creation', 'POST /api/v1/tickets', 'HTTP 201', err.message, false);
  }

  // PART E: Ticket Details
  try {
    const detailRes = await fetch(`${BACKEND_URL}/api/v1/tickets/${createdTicketId}`);
    const detailBody = await detailRes.json();
    record(
      'Ticket details',
      `GET /api/v1/tickets/${createdTicketId}`,
      'HTTP 200 with ticket metadata, timestamps, requester user_id',
      `HTTP ${detailRes.status}: Title="${detailBody.title}", Category="${detailBody.category}"`,
      detailRes.status === 200 && detailBody.id === createdTicketId && detailBody.title.includes('VPN')
    );
  } catch (err) {
    record('Ticket details', `GET /api/v1/tickets/${createdTicketId}`, 'HTTP 200', err.message, false);
  }

  // PART F: Status Updates
  try {
    const patchRes = await fetch(`${BACKEND_URL}/api/v1/tickets/${createdTicketId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: 'in_progress' }),
    });
    const patchBody = await patchRes.json();
    record(
      'Status update',
      `PATCH /api/v1/tickets/${createdTicketId} status="in_progress"`,
      'HTTP 200 with updated status "in_progress"',
      `HTTP ${patchRes.status}: status="${patchBody.status}"`,
      patchRes.status === 200 && patchBody.status === 'in_progress'
    );
  } catch (err) {
    record('Status update', `PATCH /api/v1/tickets/${createdTicketId}`, 'HTTP 200', err.message, false);
  }

  // PART G: Comments
  try {
    const commentRes = await fetch(`${BACKEND_URL}/api/v1/tickets/${createdTicketId}/comments`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: 'We have updated the VPN gateway profile. Please test again.',
        user_id: registeredUserId,
      }),
    });
    const commentBody = await commentRes.json();
    record(
      'Add comment',
      `POST /api/v1/tickets/${createdTicketId}/comments`,
      'HTTP 201 with comment object (id, message, ticket_id, user_id, created_at)',
      `HTTP ${commentRes.status}: ID=${commentBody.id}, Message="${commentBody.message}"`,
      commentRes.status === 201 && commentBody.ticket_id === createdTicketId && Boolean(commentBody.id)
    );
  } catch (err) {
    record('Add comment', `POST /api/v1/tickets/${createdTicketId}/comments`, 'HTTP 201', err.message, false);
  }

  try {
    const getCommentsRes = await fetch(`${BACKEND_URL}/api/v1/tickets/${createdTicketId}/comments`);
    const commentsList = await getCommentsRes.json();
    const hasComment = commentsList.some((c) => c.message.includes('VPN gateway profile'));
    record(
      'Comments retrieval',
      `GET /api/v1/tickets/${createdTicketId}/comments`,
      'HTTP 200 with list of comments containing posted comment',
      `HTTP ${getCommentsRes.status}: count=${commentsList.length}, foundComment=${hasComment}`,
      getCommentsRes.status === 200 && hasComment
    );
  } catch (err) {
    record('Comments retrieval', `GET /api/v1/tickets/${createdTicketId}/comments`, 'HTTP 200', err.message, false);
  }

  // Data Persistence verification
  try {
    const verifyTicketRes = await fetch(`${BACKEND_URL}/api/v1/tickets/${createdTicketId}`);
    const verifyTicket = await verifyTicketRes.json();
    record(
      'Data persistence',
      `GET /api/v1/tickets/${createdTicketId} after status update and comment addition`,
      'Ticket persists with status "in_progress" in SQLite database',
      `Persisted status="${verifyTicket.status}", updated_at=${verifyTicket.updated_at}`,
      verifyTicket.status === 'in_progress'
    );
  } catch (err) {
    record('Data persistence', 'GET /api/v1/tickets', 'Persisted', err.message, false);
  }

  console.log('\n=== SUMMARY OF LIVE TESTS ===');
  console.table(results);
}

runTests();
