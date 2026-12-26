-- ==============================================================================
-- GoAified HR/IT Helpdesk Seed Data (synthetic demo records only)
-- ==============================================================================

INSERT INTO employees (
    employee_id, full_name, work_email, department, role_title, manager_id,
    office_location, employment_type, join_date, status,
    personal_email, phone_number, home_address, gov_id_number, bank_account, annual_salary_inr, date_of_birth
) VALUES
    ('E101', 'Aarav Mehta', 'aarav.mehta@goaified.io', 'Engineering', 'VP of Engineering', NULL,
     'Bengaluru', 'Full-Time', '2023-03-01', 'Active',
     'aarav.personal@example.com', '+91-9876543210', '42 Indiranagar 100ft Rd, Bengaluru 560038', 'ABCDE1234F', 'XXXX-XXXX-8821', 4800000, '1988-07-14'),
    ('E102', 'Priya Nair', 'priya.nair@goaified.io', 'Engineering', 'Senior AI Engineer', 'E101',
     'Bengaluru', 'Full-Time', '2024-01-15', 'Active',
     'priya.nair94@example.com', '+91-9811122233', '18 Koramangala 4th Block, Bengaluru 560034', 'FGHIJ5678K', 'XXXX-XXXX-4410', 2600000, '1994-11-22'),
    ('E103', 'Rohan Verma', 'rohan.verma@goaified.io', 'People Ops', 'HR Manager', NULL,
     'Delhi', 'Full-Time', '2023-06-10', 'Active',
     'rohan.v@example.com', '+91-9910099100', '27 Hauz Khas Enclave, New Delhi 110016', 'KLMNO9012P', 'XXXX-XXXX-3309', 2100000, '1991-02-05'),
    ('E104', 'Ananya Iyer', 'ananya.iyer@goaified.io', 'IT Operations', 'IT Security Lead', 'E101',
     'Bengaluru', 'Full-Time', '2023-09-01', 'Active',
     'ananya.i@example.com', '+91-9845011223', '9 HSR Layout Sector 2, Bengaluru 560102', 'PQRST3456U', 'XXXX-XXXX-7745', 2400000, '1993-05-19'),
    ('E105', 'Kabir Sharma', 'kabir.sharma@goaified.io', 'Product', 'Product Manager', 'E101',
     'Delhi', 'Full-Time', '2024-05-20', 'Active',
     'kabir.s@example.com', '+91-9818877665', '114 Greater Kailash II, New Delhi 110048', 'UVWXY7890Z', 'XXXX-XXXX-1198', 2900000, '1992-09-08'),
    ('E106', 'Meera Joshi', 'meera.joshi@goaified.io', 'Engineering', 'AI Agent Engineer Intern', 'E102',
     'Bengaluru', 'Intern', '2026-07-01', 'Active',
     'meera.joshi@example.com', '+91-9765432109', '55 BTM Layout 2nd Stage, Bengaluru 560076', 'LMNOP2468Q', 'XXXX-XXXX-5562', 240000, '2003-04-30'),
    ('E107', 'Vikram Rao', 'vikram.rao@goaified.io', 'Sales', 'Solutions Architect', 'E105',
     'Delhi', 'Full-Time', '2024-11-04', 'Active',
     'vikram.r@example.com', '+91-9871100220', '73 DLF Phase 3, Gurugram 122002', 'QRSTU1357V', 'XXXX-XXXX-6634', 2200000, '1990-12-11'),
    ('E108', 'Neha Kulkarni', 'neha.kulkarni@goaified.io', 'Finance', 'Finance Controller', 'E103',
     'Bengaluru', 'Full-Time', '2023-10-12', 'Active',
     'neha.k@example.com', '+91-9886044556', '301 Jayanagar 3rd Block, Bengaluru 560011', 'VWXYZ9753A', 'XXXX-XXXX-2281', 2500000, '1989-08-25')
ON CONFLICT (employee_id) DO NOTHING;

INSERT INTO leave_balances (
    employee_id, leave_year, annual_total, annual_used, sick_total, sick_used,
    casual_total, casual_used, comp_off_total, comp_off_used
) VALUES
    ('E101', 2026, 18, 9,  10, 2, 6, 3, 2, 1),
    ('E102', 2026, 18, 6,  10, 2, 6, 2, 1, 0),  -- E102: 12 annual, 8 sick, 4 casual, 1 comp-off = 25 total remaining
    ('E103', 2026, 18, 12, 10, 1, 6, 4, 0, 0),
    ('E104', 2026, 18, 4,  10, 3, 6, 1, 3, 1),
    ('E105', 2026, 18, 10, 10, 5, 6, 2, 0, 0),
    ('E106', 2026, 6,  1,  5,  1, 3, 0, 0, 0),
    ('E107', 2026, 18, 14, 10, 4, 6, 5, 1, 0),
    ('E108', 2026, 18, 7,  10, 0, 6, 2, 2, 2)
ON CONFLICT (employee_id, leave_year) DO NOTHING;

INSERT INTO leave_requests (employee_id, leave_type, start_date, end_date, days_count, status, reason, approved_by) VALUES
    ('E102', 'Annual',   '2026-03-16', '2026-03-19', 4.0, 'Approved', 'Family trip to Coorg', 'E101'),
    ('E102', 'Sick',     '2026-05-04', '2026-05-05', 2.0, 'Approved', 'Viral fever recovery', 'E101'),
    ('E102', 'Casual',   '2026-08-14', '2026-08-14', 1.0, 'Approved', 'Personal errand', 'E101'),
    ('E102', 'Annual',   '2026-10-12', '2026-10-13', 2.0, 'Approved', 'Diwali travel', 'E101'),
    ('E102', 'Casual',   '2026-11-20', '2026-11-20', 1.0, 'Approved', 'Dentist appointment', 'E101'),
    ('E102', 'Annual',   '2027-01-04', '2027-01-06', 3.0, 'Pending',  'New Year extended break', 'E101'),
    ('E104', 'Comp-Off', '2026-09-07', '2026-09-07', 1.0, 'Approved', 'Weekend SOC migration', 'E101'),
    ('E105', 'Sick',     '2026-11-09', '2026-11-11', 3.0, 'Approved', 'Migraine rest', 'E101'),
    ('E106', 'Annual',   '2026-10-19', '2026-10-19', 1.0, 'Approved', 'College exam', 'E102'),
    ('E107', 'Annual',   '2026-12-28', '2026-12-30', 3.0, 'Pending',  'Year-end vacation', 'E105');

INSERT INTO it_assets (asset_id, employee_id, asset_type, model_name, serial_number, assigned_date, warranty_expiry, asset_status) VALUES
    ('AST-1001', 'E101', 'Laptop',  'MacBook Pro 16" M3 Max', 'MBP-GAF-001', '2024-02-01', '2027-02-01', 'Assigned'),
    ('AST-1002', 'E102', 'Laptop',  'MacBook Pro 14" M3 Pro', 'MBP-GAF-002', '2024-01-15', '2027-01-15', 'Assigned'),
    ('AST-1003', 'E102', 'Monitor', 'Dell UltraSharp U2723QE 27"', 'MON-GAF-014', '2024-01-20', '2027-01-20', 'Assigned'),
    ('AST-1004', 'E102', 'YubiKey', 'YubiKey 5C NFC', 'YBK-GAF-002', '2024-01-15', NULL, 'Assigned'),
    ('AST-1005', 'E103', 'Laptop',  'MacBook Air 15" M3', 'MBA-GAF-003', '2024-04-10', '2027-04-10', 'Assigned'),
    ('AST-1006', 'E104', 'Laptop',  'ThinkPad X1 Carbon Gen 12', 'TPD-GAF-004', '2024-03-01', '2027-03-01', 'Assigned'),
    ('AST-1007', 'E105', 'Laptop',  'MacBook Pro 14" M3', 'MBP-GAF-005', '2024-05-20', '2027-05-20', 'Assigned'),
    ('AST-1008', 'E106', 'Laptop',  'MacBook Air 13" M3', 'MBA-GAF-006', '2026-07-01', '2029-07-01', 'Assigned'),
    ('AST-1009', 'E107', 'Laptop',  'Dell XPS 14 9440', 'DXP-GAF-007', '2024-11-04', '2027-11-04', 'Assigned'),
    ('AST-1010', 'E108', 'Laptop',  'MacBook Air 15" M3', 'MBA-GAF-008', '2023-10-12', '2026-10-12', 'Due for Refresh')
ON CONFLICT (asset_id) DO NOTHING;

INSERT INTO tickets (ticket_id, employee_id, category, priority, summary, description, status, external_ref) VALUES
    ('TKT-1001', 'E102', 'IT', 'P3', 'Request access to staging LangSmith workspace', 'Need read/write trace access for evaluating the helpdesk agent.', 'Open', NULL),
    ('TKT-1002', 'E104', 'IT', 'P2', 'Rotate AWS staging IAM keys', 'Scheduled 90-day credential rotation for staging cluster.', 'In Progress', NULL),
    ('TKT-1003', 'E107', 'HR', 'P4', 'Update emergency contact details', 'Submitted new emergency contact via People Ops form.', 'Resolved', NULL),
    ('TKT-1004', 'E108', 'IT', 'P3', 'MacBook Air warranty renewal / refresh review', 'AST-1010 warranty expired Oct 2026; check eligibility for refresh.', 'Open', NULL)
ON CONFLICT (ticket_id) DO NOTHING;
