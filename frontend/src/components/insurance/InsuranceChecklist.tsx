import type { InsuranceChecklist } from "../../api/insurance";

interface Props {
  checklist?: InsuranceChecklist;
}

export default function InsuranceChecklistPanel({ checklist }: Props) {
  if (!checklist) return null;
  return (
    <aside className="ins-checklist">
      <div className="ins-checklist__intro">{checklist._intro}</div>
      {checklist.categories.map((cat) => (
        <div key={cat.title} className="ins-checklist__category">
          <div className="ins-checklist__category-title">{cat.title}</div>
          {cat.items.map((item) => (
            <div key={item.metric} className="ins-checklist__item">
              <div className="ins-checklist__metric">{item.metric}</div>
              <div className="ins-checklist__target">Target: {item.target}</div>
              <div className="ins-checklist__why">{item.why}</div>
            </div>
          ))}
        </div>
      ))}
    </aside>
  );
}
