import { createRouter, createWebHashHistory } from 'vue-router'
import HomeView from '@/views/HomeView.vue'
import NotFoundView from '@/views/NotFoundView.vue'
import TalkView from '@/views/TalkView.vue'
import TopicView from '@/views/TopicView.vue'
import TopicsView from '@/views/TopicsView.vue'

// Hash history: a ZIM has no server able to rewrite URLs to index.html
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView
    },
    {
      path: '/topics',
      name: 'topics',
      component: TopicsView
    },
    {
      path: '/topics/:slug',
      name: 'topic',
      component: TopicView,
      props: true
    },
    {
      path: '/talks/:slug',
      name: 'talk',
      component: TalkView,
      props: true
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: NotFoundView
    }
  ],
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    // Searching and filtering replace the address of a list: the reader stays
    // where they are. A link to the page they are on is another matter.
    if (to.path === from.path && window.history.state?.replaced) return false
    return { top: 0 }
  }
})

export default router
