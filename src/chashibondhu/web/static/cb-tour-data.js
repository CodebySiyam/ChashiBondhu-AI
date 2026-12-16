/* ChashiBondhu guided tour: the words and the steps. Edit here; the engine is in cb-tour.js.
   A step:  { path, goto, target, icon, title:{bn,en}, text:{bn,en}, cta:{href,bn,en} }
     path   regular expression for the page the step belongs to (pathname + query). No path = shows on any page.
     goto   where to go when the person is on another page: a text address, or a function returning one (or a Promise).
     target what to point at: a list of CSS selectors (the first one that is visible wins), or functions that return an element.
            Nothing found (for example on a small phone) = the step is shown in the middle of the screen. */
(function () {
  "use strict";
  /* open the first product of the market (looks it up, so the tour always has a real product to show) */
  function firstProduct() {
    return fetch("/market", { credentials: "same-origin" }).then(function (r) { return r.text(); })
      .then(function (h) { var m = h.match(/href="(\/market\/\d+)"/); return m ? m[1] : "/market"; })
      .catch(function () { return "/market"; });
  }
  /* the whole row of a form field, found by the input's name */
  function row(name) {
    return function () { var i = document.querySelector('[name="' + name + '"]'); return i ? (i.closest(".cb-field, .cb-fl, fieldset") || i) : null; };
  }
  var T = function (bn, en) { return { bn: bn, en: en }; };

  window.CB_TOUR_CHOICES = [
    { id: "guest", icon: "fa-eye", title: T("আমি সাইটটি ঘুরে দেখছি", "I am just looking around"), sub: T("দেখা, কেনা ও অর্ডার, অ্যাকাউন্ট ছাড়াই", "Browse and order without an account") },
    { id: "join_farmer", icon: "fa-tractor", title: T("আমি কৃষক, যোগ দিতে চাই", "I am a farmer, I want to join"), sub: T("অ্যাকাউন্ট খোলা শিখুন", "Learn how to open an account") },
    { id: "join_customer", icon: "fa-basket-shopping", title: T("আমি ক্রেতা, যোগ দিতে চাই", "I am a buyer, I want to join"), sub: T("অ্যাকাউন্ট খোলা শিখুন", "Learn how to open an account") }
  ];

  window.CB_TOURS = {
    /* ---------------------------------------------------------------- visitor without an account */
    guest: { steps: [
      { icon: "fa-seedling", title: T("চাষীবন্ধুতে স্বাগতম", "Welcome to ChashiBondhu"),
        text: T("এখানে কৃষক সরাসরি ক্রেতার কাছে ফসল বিক্রি করেন। চলুন, এক মিনিটে ঘুরে দেখি।", "Farmers sell straight to buyers here. Let us take a one-minute look around.") },
      { path: "^/$", goto: "/", target: ["#ai-ask"], icon: "fa-wand-magic-sparkles", title: T("চাষের প্রশ্ন করুন", "Ask a farming question"),
        text: T("এই ঘরে চাষের যেকোনো প্রশ্ন লিখুন, উত্তর পাবেন। এটি নমুনা, কয়েকবার চেষ্টা করা যায়।", "Type any farming question here and get an answer. This is a sample, you can try it a few times.") },
      { path: "^/market($|\\?)", goto: "/market", target: [".cb-filter .cb-search", ".cb-search", "form.cb-filter"], icon: "fa-magnifying-glass", title: T("পণ্য খুঁজুন", "Search for produce"),
        text: T("এখানে লিখে পণ্য খুঁজুন, যেমন: আলু। ধরন বেছেও খুঁজতে পারেন।", "Type here to find produce, for example: potato. You can also choose a type.") },
      { path: "^/market($|\\?)", goto: "/market", target: [".cb-grid .cb-card", ".cb-grid"], icon: "fa-store", title: T("পণ্যে চাপুন", "Tap a product"),
        text: T("যে পণ্য পছন্দ হয় তাতে চাপুন। দাম, কত আছে আর কৃষকের নাম দেখতে পাবেন।", "Tap the one you like. You will see the price, the stock and the farmer.") },
      { path: "^/market/\\d+$", goto: firstProduct, target: [".cb-facts-list"], icon: "fa-tractor", title: T("কৃষক ও এলাকা", "The farmer and the area"),
        text: T("এখানে কৃষক কে, কোন এলাকার, আর কত পণ্য আছে দেখুন। \"আগাম\" চিহ্ন মানে ফসল এখনো মাঠে।", "See who the farmer is, the area, and how much is available. A \"pre-harvest\" tag means the crop is still in the field.") },
      { path: "^/market/\\d+$", goto: firstProduct, target: [".cb-buy"], icon: "fa-cart-shopping", title: T("পরিমাণ দিন, কার্টে যোগ করুন", "Choose the amount and add to cart"),
        text: T("কতটুকু লাগবে লিখুন। তারপর \"কার্টে যোগ করুন\" চাপুন।", "Write how much you need. Then press \"Add to cart\".") },
      { path: "^/cart", goto: "/cart", target: ["a.cb-btn[href=\"/checkout\"]", "a[href=\"/checkout\"]"], icon: "fa-receipt", title: T("অর্ডার করুন", "Place the order"),
        text: T("কার্টে পণ্য থাকলে \"অর্ডার করুন\" চাপুন। নাম, মোবাইল নম্বর আর ঠিকানা দিন। এখন শুধু ক্যাশ অন ডেলিভারি: পণ্য হাতে পেয়ে টাকা দেবেন।", "With items in the cart press \"Checkout\". Give your name, mobile number and address. Only Cash on Delivery for now: you pay when you receive the produce.") },
      { icon: "fa-phone", title: T("অর্ডারের পর", "After you order"),
        text: T("আমাদের দল ফোন করে অর্ডার নিশ্চিত করবে, তাই ফোন কাছে রাখুন। অর্ডারের পর পাওয়া লিংকটি সংরক্ষণ করুন, ওখানে অবস্থা দেখা যাবে।", "Our team will phone to confirm, so keep your phone close. Save the link you get after ordering, it shows the order status."),
        cta: { href: "/market", bn: "বাজারে যান", en: "Go to the market" } }
    ] },

    /* ---------------------------------------------------------------- farmer who wants to join */
    join_farmer: { steps: [
      { path: "^/register(\\?as=farmer)?$", goto: "/register?as=farmer", target: ["form[action=\"/register\"]"], icon: "fa-tractor", title: T("কৃষক হিসেবে যোগ দিন", "Join as a farmer"),
        text: T("বিনা খরচে অ্যাকাউন্ট খুলুন। শুধু কয়েকটি ঘর পূরণ করতে হবে।", "Opening an account is free. You only fill in a few boxes.") },
      { path: "^/register(\\?as=farmer)?$", goto: "/register?as=farmer", target: ["#full_name"], icon: "fa-user", title: T("আপনার নাম", "Your name"), text: T("এখানে আপনার নাম লিখুন।", "Write your name here.") },
      { path: "^/register(\\?as=farmer)?$", goto: "/register?as=farmer", target: ["#phone"], icon: "fa-phone", title: T("মোবাইল নম্বর", "Mobile number"),
        text: T("আপনার মোবাইল নম্বর লিখুন। এই নম্বর দিয়েই পরে লগইন করবেন।", "Write your mobile number. You will log in with this number later.") },
      { path: "^/register(\\?as=farmer)?$", goto: "/register?as=farmer", target: ["input[name=\"password\"]"], icon: "fa-key", title: T("পাসওয়ার্ড", "Password"),
        text: T("নিজের মনে রাখার মতো একটি গোপন শব্দ বা সংখ্যা দিন, অন্তত ৬টি। চোখের চিহ্নে চাপলে লেখা দেখা যাবে।", "Choose a secret word or number you can remember, at least 6. Tap the eye to see what you typed.") },
      { path: "^/register(\\?as=farmer)?$", goto: "/register?as=farmer", target: ["form[action=\"/register\"] button[type=\"submit\"]"], icon: "fa-user-plus", title: T("অ্যাকাউন্ট খুলুন", "Create the account"),
        text: T("সব লেখা হলে এই সবুজ বোতাম চাপুন। তাহলেই আপনার অ্যাকাউন্ট খোলা হবে।", "When everything is filled in, press this green button. Your account is then created.") },
      { icon: "fa-right-to-bracket", title: T("পরের বার লগইন", "Next time: log in"),
        text: T("পরের বার মোবাইল নম্বর আর পাসওয়ার্ড দিয়ে লগইন করবেন। লগইনের পর আবার \"ঘুরে দেখুন\" চাপলে আপনার ড্যাশবোর্ড দেখিয়ে দেব।", "Next time log in with your mobile number and password. After logging in press \"Take a tour\" again and I will show your dashboard."),
        cta: { href: "/login?as=farmer", bn: "লগইন পাতা", en: "Log in page" } }
    ] },

    /* ---------------------------------------------------------------- customer who wants to join */
    join_customer: { steps: [
      { path: "^/register\\?as=customer$", goto: "/register?as=customer", target: ["form[action=\"/register/customer\"]"], icon: "fa-basket-shopping", title: T("ক্রেতা হিসেবে যোগ দিন", "Join as a buyer"),
        text: T("বিনা খরচে অ্যাকাউন্ট খুলুন। অর্ডার আর প্রিয় পণ্য এক জায়গায় থাকবে।", "Opening an account is free. Your orders and favourites stay in one place.") },
      { path: "^/register\\?as=customer$", goto: "/register?as=customer", target: ["#full_name"], icon: "fa-user", title: T("আপনার নাম", "Your name"), text: T("এখানে আপনার নাম লিখুন।", "Write your name here.") },
      { path: "^/register\\?as=customer$", goto: "/register?as=customer", target: ["#phone"], icon: "fa-phone", title: T("মোবাইল নম্বর", "Mobile number"),
        text: T("অর্ডার নিশ্চিত করতে আমরা এই নম্বরে ফোন করব।", "We phone this number to confirm your orders.") },
      { path: "^/register\\?as=customer$", goto: "/register?as=customer", target: ["#email", "input[name=\"email\"]"], icon: "fa-envelope", title: T("ইমেইল", "Email"),
        text: T("এই ইমেইল দিয়ে লগইন করবেন। যেমন: name@gmail.com", "You will log in with this email, for example name@gmail.com.") },
      { path: "^/register\\?as=customer$", goto: "/register?as=customer", target: ["input[name=\"password\"]"], icon: "fa-key", title: T("পাসওয়ার্ড", "Password"),
        text: T("নিজের মনে রাখার মতো একটি গোপন শব্দ বা সংখ্যা দিন, অন্তত ৬টি।", "Choose a secret word or number you can remember, at least 6.") },
      { path: "^/register\\?as=customer$", goto: "/register?as=customer", target: ["form[action=\"/register/customer\"] button[type=\"submit\"]"], icon: "fa-user-plus", title: T("অ্যাকাউন্ট খুলুন", "Create the account"),
        text: T("সব লেখা হলে এই সবুজ বোতাম চাপুন।", "When everything is filled in, press this green button."),
        cta: { href: "/market", bn: "বাজার দেখুন", en: "Browse the market" } }
    ] },

    /* ---------------------------------------------------------------- logged-in farmer */
    farmer: { steps: [
      { path: "^/farmer$", goto: "/farmer", icon: "fa-tractor", title: T("আপনার ড্যাশবোর্ড", "Your dashboard"),
        text: T("এটি আপনার নিজের পাতা। এখান থেকে পণ্য যোগ করবেন, অর্ডার দেখবেন, আয়ের হিসাব রাখবেন।", "This is your own page. Here you add products, see orders and keep your earnings.") },
      { path: "^/farmer$", goto: "/farmer", target: [".cb-kpis", ".cb-banner"], icon: "fa-chart-line", title: T("এক নজরে হিসাব", "Your numbers at a glance"),
        text: T("এখানে আপনার পণ্য, অর্ডার আর আয়ের সংখ্যা দেখতে পাবেন।", "Your products, orders and earnings show up here.") },
      { path: "^/farmer$", goto: "/farmer", target: [".cb-side a[href=\"/farmer/listings/new\"]", ".cb-quick a[href=\"/farmer/listings/new\"]", "a.cb-qa[href=\"/farmer/listings/new\"]"], icon: "fa-circle-plus", title: T("পণ্য যোগ করুন", "Add a product"),
        text: T("বিক্রি করতে চাইলে এখানে চাপুন। চলুন, এখন পণ্য যোগ করার পাতাটি দেখি।", "To sell something, tap here. Let us look at the add-product page now.") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: [row("listing_type")], icon: "fa-seedling", title: T("এখন আছে, না আগাম ফসল?", "Ready now, or expected harvest?"),
        text: T("ফসল তোলা থাকলে \"এখন পাওয়া যায়\" বেছে নিন। মাঠে থাকলে \"আগাম ফসল\" বেছে নিন।", "If it is harvested choose \"Available now\". If it is still in the field choose \"Expected harvest\".") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: ["#title"], icon: "fa-pen", title: T("পণ্যের নাম", "Name of the product"),
        text: T("পণ্যের নাম লিখুন, যেমন: ডায়মন্ড আলু।", "Write the name, for example: Diamond potato.") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: ["#price"], icon: "fa-bangladeshi-taka-sign", title: T("দাম আপনি ঠিক করুন", "You set the price"),
        text: T("প্রতি কেজি বা প্রতি এককের দাম লিখুন। পরে ইচ্ছামতো বদলাতে পারবেন।", "Write the price per kg or per unit. You can change it any time.") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: ["#image", "input[type=\"file\"]"], icon: "fa-camera", title: T("ছবি দিন", "Add a photo"),
        text: T("দিনের আলোতে পরিষ্কার ছবি তুলে দিন। ভালো ছবিতে বেশি অর্ডার আসে।", "Add a clear photo taken in daylight. Good photos bring more orders.") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: ["form[data-preview-form] button[type=\"submit\"]"], icon: "fa-eye", title: T("দেখে নিয়ে প্রকাশ করুন", "Check and publish"),
        text: T("এই বোতাম চাপলে আগে দেখে নিতে পারবেন, তারপর প্রকাশ হবে। নেট না থাকলে \"ফোনে রাখুন\" চাপুন, পরে পাঠাতে পারবেন।", "This button shows a preview first, then publishes. With no internet press \"Keep on phone only\" and send it later.") },
      { path: "^/farmer/orders", goto: "/farmer/orders", target: [".cb-cardlist", ".cb-empty-box"], icon: "fa-receipt", title: T("অর্ডার দেখুন", "Your orders"),
        text: T("ক্রেতা অর্ডার দিলে এখানে দেখবেন। \"নিশ্চিত\" বা \"বাতিল\" চাপুন, তারপর অর্ডার যত এগোবে অবস্থা বদলে দিন।", "New orders appear here. Press Confirm or Reject, then update the status as the order moves.") },
      { path: "^/farmer/prices", goto: "/farmer/prices", target: [".cb-tablewrap", ".cb-table", ".cb-empty-box"], icon: "fa-chart-line", title: T("বাজার দর", "Market prices"),
        text: T("দাম ঠিক করার আগে এখানে বাজারে এখন কত দাম চলছে দেখে নিন।", "Before you set a price, look here to see current market prices.") },
      { icon: "fa-wand-magic-sparkles", title: T("এআই সহায়তা", "AI help"),
        text: T("ওপরের \"AI সহায়তা\" চেপে চাষের প্রশ্ন করুন বা পাতার ছবি দিন। ওষুধ বা সার দেওয়ার আগে কৃষি অফিসে জিজ্ঞেস করুন।", "Use \"AI help\" at the top to ask a farming question or send a leaf photo. Ask your agriculture office before using any fertilizer or pesticide."),
        target: ["a.cb-ai-link"], cta: { href: "/farmer", bn: "ড্যাশবোর্ডে যান", en: "Go to dashboard" } }
    ] },

    /* ---------------------------------------------------------------- logged-in customer */
    customer: { steps: [
      { path: "^/customer$", goto: "/customer", icon: "fa-basket-shopping", title: T("আপনার পাতা", "Your page"),
        text: T("এখান থেকে অর্ডার, প্রিয় পণ্য আর নোটিফিকেশন দেখবেন।", "Here you see your orders, favourites and notifications.") },
      { path: "^/market($|\\?)", goto: "/market", target: [".cb-filter .cb-search", ".cb-search", "form.cb-filter"], icon: "fa-magnifying-glass", title: T("পণ্য খুঁজুন", "Search for produce"),
        text: T("এখানে লিখে পণ্য খুঁজুন, যেমন: আলু।", "Type here to find produce, for example: potato.") },
      { path: "^/market/\\d+$", goto: function () { return fetch("/market", { credentials: "same-origin" }).then(function (r) { return r.text(); }).then(function (h) { var m = h.match(/href="(\/market\/\d+)"/); return m ? m[1] : "/market"; }).catch(function () { return "/market"; }); },
        target: [".cb-buy"], icon: "fa-cart-shopping", title: T("কার্টে যোগ করুন", "Add to cart"),
        text: T("পরিমাণ লিখে \"কার্টে যোগ করুন\" চাপুন। পণ্য পছন্দ হলে সংরক্ষণ করে রাখতেও পারেন।", "Write the amount and press \"Add to cart\". You can also save a product you like.") },
      { path: "^/cart", goto: "/cart", target: ["a.cb-btn[href=\"/checkout\"]", "a[href=\"/checkout\"]"], icon: "fa-receipt", title: T("অর্ডার করুন", "Place the order"),
        text: T("কার্টে পণ্য থাকলে \"অর্ডার করুন\" চাপুন। ঠিকানা আর মোবাইল নম্বর দিন। এখন শুধু ক্যাশ অন ডেলিভারি।", "With items in the cart press \"Checkout\". Give your address and mobile number. Only Cash on Delivery for now.") },
      { path: "^/customer/orders", goto: "/customer/orders", target: [".cb-cardlist", ".cb-empty-box"], icon: "fa-route", title: T("আমার অর্ডার", "My orders"),
        text: T("এখানে অর্ডারের অবস্থা দেখবেন: অপেক্ষমাণ, নিশ্চিত, পাঠানো হয়েছে, সম্পন্ন। অপেক্ষমাণ থাকলে বাতিল করা যায়।", "See the status here: Pending, Confirmed, Shipped, Completed. You can cancel while it is pending.") },
      { path: "^/requests", goto: "/requests", target: ["form.cb-form", ".cb-box", ".cb-empty-box"], icon: "fa-handshake", title: T("আগাম চাহিদা", "Ask in advance"),
        text: T("যে ফসল এখনো বাজারে নেই, তার চাহিদা এখানে জানান। কৃষকেরা আগ্রহ দেখালে আপনি জানতে পারবেন।", "Ask here for a crop that is not in the market yet. You hear back when farmers are interested.") },
      { icon: "fa-heart", title: T("সমস্যা হলে জানান", "If something goes wrong"),
        text: T("কোনো সমস্যা হলে \"অভিযোগ\" পাতায় জানান, অথবা আমাদের ফোন করুন। ঘুরে দেখা শেষ!", "If there is a problem tell us on the Complaints page or phone us. That is the end of the tour!"),
        cta: { href: "/customer", bn: "আমার পাতায় যান", en: "Go to my page" } }
    ] }
  };
})();
