// Target roles offered on the new-interview form, grouped for the dropdown.

export const OTHER_ROLE = 'Other (type your role)';

export const ROLE_GROUPS: { group: string; roles: string[] }[] = [
  {
    group: 'AI & Data',
    roles: [
      'AI Engineer',
      'Generative AI Engineer',
      'Prompt Engineer',
      'Machine Learning Engineer',
      'Data Scientist',
      'Data Analyst',
      'Data Engineer',
    ],
  },
  {
    group: 'Software Engineering',
    roles: [
      'Software Engineer',
      'Backend Engineer',
      'Frontend Engineer',
      'Full Stack Engineer',
      'Mobile App Developer',
      'QA / Test Automation Engineer',
    ],
  },
  {
    group: 'Cloud & Security',
    roles: [
      'Cloud Engineer',
      'DevOps Engineer',
      'Site Reliability Engineer',
      'Solutions Architect',
      'Cybersecurity Analyst',
    ],
  },
  {
    group: 'Product & Business',
    roles: ['Product Manager', 'Project Manager', 'Scrum Master', 'Business Analyst'],
  },
  {
    group: 'Design & Research',
    roles: ['UI/UX Designer', 'Product Designer', 'UX Researcher', 'Research Engineer'],
  },
  { group: 'Other', roles: [OTHER_ROLE] },
];
