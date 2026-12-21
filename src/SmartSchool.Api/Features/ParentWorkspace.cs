using Dapper;
using SmartSchool.Application.Identity;
using SmartSchool.Application.Persistence;
using SmartSchool.SharedKernel.Constants;

namespace SmartSchool.Api.Features;

/// <summary>A guardian-scoped read slice. No student or tenant identifiers are accepted from the browser.</summary>
public static class ParentWorkspace
{
    public sealed record Guardian(Guid GuardianId, string FullName);
    public sealed record Child(
        Guid StudentId, string? StudentNumber, string FirstName, string? LastName,
        bool CanViewAcademics, bool CanViewFinance, long? AttendanceMarks,
        long? PresentMarks, long? LateMarks, long? AbsentMarks,
        long? ExcusedMarks, long? LeaveMarks, long? OutstandingInvoices, decimal? OutstandingBalance);
    public sealed record PublishedResult(Guid StudentId, string ExamName, string SubjectName,
        string ExamDate, decimal? Percentage, string? Grade, bool IsAbsent);
    public sealed record Response(Guardian Guardian, IReadOnlyList<Child> Children,
        IReadOnlyList<PublishedResult> Results);

    public static async Task<IResult> Handle(
        ICurrentUser user, IDbConnectionFactory connections, CancellationToken cancellationToken)
    {
        // The authenticated guardian account must be linked to an active guardian row.
        // Do not use browser IDs, email, or the historic EmployeeId actor claim as authority.
        if (!user.IsAuthenticated || !user.IsInRole(SmartSchoolRoles.Parent)
            || user.TenantId is not Guid tenant || user.UserId == Guid.Empty)
            return Results.Forbid();

        await using var connection = await connections.OpenConnectionAsync(cancellationToken);
        const string guardianSql = """
            SELECT guardian_id AS "GuardianId", full_name AS "FullName"
            FROM student.guardian
            WHERE tenant_id=@TenantId AND user_id=@UserId AND is_active=TRUE
            """;
        var guardians = (await connection.QueryAsync<Guardian>(
            new CommandDefinition(guardianSql, new { TenantId = tenant, user.UserId },
                cancellationToken: cancellationToken))).AsList();
        if (guardians.Count != 1)
            return Results.NotFound(new { message = "Ask the school to link your guardian account." });

        const string childrenSql = """
            SELECT s.student_id AS "StudentId", s.student_number AS "StudentNumber",
                   s.first_name AS "FirstName", s.last_name AS "LastName",
                   sg.can_view_academics AS "CanViewAcademics", sg.can_view_finance AS "CanViewFinance",
                   CASE WHEN sg.can_view_academics THEN attendance.total END AS "AttendanceMarks",
                   CASE WHEN sg.can_view_academics THEN attendance.present END AS "PresentMarks",
                   CASE WHEN sg.can_view_academics THEN attendance.late END AS "LateMarks",
                   CASE WHEN sg.can_view_academics THEN attendance.absent END AS "AbsentMarks",
                   CASE WHEN sg.can_view_academics THEN attendance.excused END AS "ExcusedMarks",
                   CASE WHEN sg.can_view_academics THEN attendance.leave_count END AS "LeaveMarks",
                   CASE WHEN sg.can_view_finance THEN finance.total END AS "OutstandingInvoices",
                   CASE WHEN sg.can_view_finance THEN finance.balance END AS "OutstandingBalance"
            FROM student.student_guardian sg
            JOIN student.guardian g ON g.guardian_id=sg.guardian_id AND g.tenant_id=sg.tenant_id
            JOIN student.student s ON s.student_id=sg.student_id AND s.tenant_id=sg.tenant_id
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS total,
                       COUNT(*) FILTER (WHERE a.attendance_status='PRESENT') AS present,
                       COUNT(*) FILTER (WHERE a.attendance_status='LATE') AS late,
                       COUNT(*) FILTER (WHERE a.attendance_status='ABSENT') AS absent,
                       COUNT(*) FILTER (WHERE a.attendance_status='EXCUSED') AS excused,
                       COUNT(*) FILTER (WHERE a.attendance_status='LEAVE') AS leave_count
                FROM student.attendance a
                WHERE sg.can_view_academics AND a.tenant_id=sg.tenant_id AND a.student_id=s.student_id
                  AND a.is_active=TRUE AND a.attendance_status IS NOT NULL
                  AND a.attendance_date BETWEEN CURRENT_DATE-29 AND CURRENT_DATE
            ) attendance ON TRUE
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS total, COALESCE(SUM(i.balance_amount),0) AS balance
                FROM finance.student_invoice i
                WHERE sg.can_view_finance AND i.tenant_id=sg.tenant_id AND i.student_id=s.student_id
                  AND i.is_active=TRUE AND i.status NOT IN ('PAID','CANCELLED')
            ) finance ON TRUE
            WHERE sg.tenant_id=@TenantId AND sg.guardian_id=@GuardianId
              AND g.user_id=@UserId AND g.is_active=TRUE AND s.is_active=TRUE AND sg.is_active=TRUE
            ORDER BY s.first_name,s.last_name,s.student_id
            """;
        var guardian = guardians[0];
        var children = (await connection.QueryAsync<Child>(new CommandDefinition(childrenSql,
            new { TenantId = tenant, guardian.GuardianId, user.UserId },
            cancellationToken: cancellationToken))).AsList();
        const string resultsSql = """
            WITH ranked AS (
                SELECT r.student_id AS "StudentId", e.name AS "ExamName", es.name AS "SubjectName",
                       to_char(es.exam_date,'YYYY-MM-DD') AS "ExamDate", r.percentage AS "Percentage",
                       r.grade AS "Grade", r.is_absent AS "IsAbsent",
                       row_number() OVER (PARTITION BY r.student_id ORDER BY es.exam_date DESC NULLS LAST,r.student_exam_result_id) AS rn
                FROM exam.student_exam_result r
                JOIN exam.exam_subject es ON es.exam_subject_id=r.exam_subject_id AND es.tenant_id=r.tenant_id
                JOIN exam.exam e ON e.exam_id=es.exam_id AND e.tenant_id=r.tenant_id
                WHERE r.tenant_id=@TenantId AND r.is_active AND es.is_active AND e.is_active
                  AND e.status='PUBLISHED'
                  AND EXISTS (
                    SELECT 1 FROM student.student_guardian sg
                    JOIN student.guardian g ON g.guardian_id=sg.guardian_id AND g.tenant_id=sg.tenant_id
                    JOIN student.student s ON s.student_id=sg.student_id AND s.tenant_id=sg.tenant_id
                    WHERE sg.tenant_id=@TenantId AND sg.student_id=r.student_id AND sg.guardian_id=@GuardianId
                      AND g.user_id=@UserId AND g.is_active AND s.is_active AND sg.is_active AND sg.can_view_academics
                  )
            )
            SELECT "StudentId","ExamName","SubjectName",COALESCE("ExamDate",'') AS "ExamDate",
                   "Percentage","Grade","IsAbsent" FROM ranked WHERE rn<=20 ORDER BY "StudentId",rn
            """;
        var results = (await connection.QueryAsync<PublishedResult>(new CommandDefinition(resultsSql,
            new { TenantId = tenant, guardian.GuardianId, user.UserId },
            cancellationToken: cancellationToken))).AsList();
        return Results.Ok(new Response(guardian, children, results));
    }
}
