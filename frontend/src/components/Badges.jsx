// Reward badges: the medallion (also used on the quiz result) and the dashboard card listing them all.
// The rules live in ../badges.js.

const dateText = (time) =>
  new Date(time).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

export function BadgeMedal({ badge }) {
  const arabic = /[؀-ۿ]/.test(badge.mark);
  return (
    <span className={"badge-medal" + (badge.earned ? " earned" : "")} lang={arabic ? "ar" : undefined}
          aria-hidden="true">
      {badge.mark}
    </span>
  );
}

export default function Badges({ badges }) {
  const earned = badges.filter((b) => b.earned).length;
  return (
    <section className="card quiz-card">
      <div className="dash-head">
        <h3>Your badges</h3>
        <span className="badge-count">{earned} of {badges.length} earned</span>
      </div>
      <ul className="badge-grid">
        {badges.map((b) => (
          <li key={b.id} className={"badge" + (b.earned ? " earned" : "")}>
            <BadgeMedal badge={b} />
            <span className="badge-name">{b.name}</span>
            <span className="badge-about">{b.about}</span>
            <span className="badge-foot">
              {b.earned ? (
                <>Earned {dateText(b.earned)}</>
              ) : (
                <>
                  <span className="meter" aria-hidden="true">
                    <span style={{ width: `${b.goal ? (b.value / b.goal) * 100 : 0}%` }} />
                  </span>
                  {b.value} of {b.goal ?? "..."}
                </>
              )}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
