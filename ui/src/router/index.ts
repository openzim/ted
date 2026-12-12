import { nextTick } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import HomeView from '@/views/HomeView.vue'
import NotFoundView from '@/views/NotFoundView.vue'
import SpeakerView from '@/views/SpeakerView.vue'
import TopicView from '@/views/TopicView.vue'
import TopicsView from '@/views/TopicsView.vue'
import { whenListShown } from '@/utils/listReady'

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
      path: '/speakers/:slug',
      name: 'speaker',
      component: SpeakerView,
      props: true
    },
    {
      path: '/talks/:slug',
      name: 'talk',
      // the player is heavy, and of no use to who only browses lists
      component: () => import('@/views/TalkView.vue'),
      props: true
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: NotFoundView
    }
  ],
  async scrollBehavior(to, from, savedPosition) {
    if (savedPosition) {
      // back to a list: where the reader was only exists once its talks are back
      await whenListShown()
      await nextTick()
      return savedPosition
    }
    // Searching and filtering replace the address of a list: the reader stays
    // where they are. A link to the page they are on is another matter.
    if (to.path === from.path && window.history.state?.replaced) return false
    return { top: 0 }
  }
})

export default router
