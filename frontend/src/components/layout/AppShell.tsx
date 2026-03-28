import type { ReactNode } from "react";
import NavBar from "./NavBar";
import SideNav from "./SideNav";
import "./AppShell.css";

interface Props {
  children: ReactNode;
}

export default function AppShell({ children }: Props) {
  return (
    <div className="shell">
      <NavBar />
      <div className="shell__body">
        <SideNav />
        <main className="shell__main">{children}</main>
      </div>
    </div>
  );
}
