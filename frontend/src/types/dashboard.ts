import type { ProblemDifficulty } from "./problem";

export interface TopicCount {
  name: string;
  solved: number;
}

export interface PersonalDashboard {
  total_solved: number;
  by_difficulty: Record<ProblemDifficulty, number>;
  by_topic: TopicCount[];
  recent_solves: { problem_id: number; title: string; solved_at: string }[];
  activity: { day: string; solves: number }[];
}

export interface CommunityDashboard {
  total_users: number;
  total_solves: number;
  unique_problems_solved: number;
  popular_problems: { problem_id: number; title: string; solvers: number }[];
  popular_topics: TopicCount[];
}
