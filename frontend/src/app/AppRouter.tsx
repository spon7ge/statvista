import { Navigate, Routes, Route } from "react-router-dom";
import { HomeChromeLayout } from "@/app/layouts/HomeChromeLayout";
import { GameDetailPage } from "@/pages/GameDetailPage";
import { LeagueMatchupsPage } from "@/pages/LeagueMatchupsPage";
import { LeaguePropPicksPage } from "@/pages/LeaguePropPicksPage";
import { MlbGameDetailPage } from "@/pages/MlbGameDetailPage";
import { MlbPlayerProfilePage } from "@/pages/MlbPlayerProfilePage";
import { MlbPropPicksPage } from "@/pages/MlbPropPicksPage";
import { NbaGameDetailPage } from "@/pages/NbaGameDetailPage";
import { NbaPlayerProfilePage } from "@/pages/NbaPlayerProfilePage";
import { NbaPropPicksPage } from "@/pages/NbaPropPicksPage";
import { NflGameDetailPage } from "@/pages/NflGameDetailPage";
import { NflPlayerProfilePage } from "@/pages/NflPlayerProfilePage";
import { NflPropPicksPage } from "@/pages/NflPropPicksPage";
import { AboutPage } from "@/pages/AboutPage";
import { SimulationsPage } from "@/pages/SimulationsPage";
import { ContactPage } from "@/pages/ContactPage";
import { BlogPage } from "@/pages/BlogPage";
import { BlogPostPage } from "@/pages/BlogPostPage";
import { FaqPage } from "@/pages/FaqPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { LANDING_HREF } from "@/features/home/lib/appNav";

export function AppRouter() {
  return (
    <Routes>
      <Route element={<HomeChromeLayout />}>
        <Route path="/" element={<Navigate to={LANDING_HREF} replace />} />
        <Route path="/games/:espnEventId" element={<GameDetailPage />} />
        <Route
          path="/wnba/matchups"
          element={<LeagueMatchupsPage league="wnba" />}
        />
        <Route path="/wnba/prop_picks" element={<LeaguePropPicksPage />} />
        <Route
          path="/wnba/prop_picks/player/:playerSlug"
          element={<Navigate to="/wnba/prop_picks" replace />}
        />

        <Route
          path="/nba/matchups"
          element={<LeagueMatchupsPage league="nba" />}
        />
        <Route
          path="/nba/games/:espnEventId"
          element={<NbaGameDetailPage />}
        />
        <Route
          path="/nba/players/:playerSlug"
          element={<NbaPlayerProfilePage />}
        />
        <Route
          path="/nfl/matchups"
          element={<LeagueMatchupsPage league="nfl" />}
        />
        <Route
          path="/nfl/games/:espnEventId"
          element={<NflGameDetailPage />}
        />
        <Route
          path="/nfl/players/:playerSlug"
          element={<NflPlayerProfilePage />}
        />
        <Route path="/nfl/prop_picks" element={<NflPropPicksPage />} />
        <Route
          path="/nfl/prop_picks/player/:playerSlug"
          element={<Navigate to="/nfl/prop_picks" replace />}
        />
        <Route path="/nba/prop_picks" element={<NbaPropPicksPage />} />
        <Route
          path="/nba/prop_picks/player/:playerSlug"
          element={<Navigate to="/nba/prop_picks" replace />}
        />
        <Route
          path="/mlb/matchups"
          element={<LeagueMatchupsPage league="mlb" />}
        />
        <Route path="/mlb/prop_picks" element={<MlbPropPicksPage />} />
        <Route
          path="/mlb/prop_picks/player/:playerSlug"
          element={<Navigate to="/mlb/prop_picks" replace />}
        />
        <Route path="/mlb/games/:gamePk" element={<MlbGameDetailPage />} />
        <Route
          path="/mlb/players/:playerSlug"
          element={<MlbPlayerProfilePage />}
        />
        <Route path="/simulations" element={<SimulationsPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/blog" element={<BlogPage />} />
        <Route path="/blog/:slug" element={<BlogPostPage />} />
        <Route path="/faq" element={<FaqPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
