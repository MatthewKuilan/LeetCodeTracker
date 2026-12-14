export type ProblemDifficulty = "Easy" | "Medium" | "Hard";
export type ProblemSortBy = "title" | "difficulty";
export type SortOrder = "asc" | "desc";

export interface Topic {
  id: number;
  name: string;
}

export interface Problem {
  id: number;
  title: string;
  difficulty: ProblemDifficulty;
  is_solved: boolean;
  external_url: string;
  topics: Topic[];
}

export interface PaginatedProblems {
  items: Problem[];
  total: number;
  page: number;
  page_size: number;
}

export interface ProblemFilters {
  topic?: string;
  difficulty?: ProblemDifficulty;
  q?: string;
  sort_by?: ProblemSortBy;
  sort_order?: SortOrder;
  page?: number;
  page_size?: number;
}

