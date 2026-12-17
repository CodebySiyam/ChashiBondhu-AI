/* ChashiBondhu guided tour v2: the words and the steps. Edit here; the engine is in cb-tour.js.
   Three kinds of tour:
     1. welcome tour for a visitor who is not logged in  (guest)         - no question asked, simple, step by step
     2. tour for a logged-in person by role               (farmer / customer)
     3. "this page" tours (p_...)  - short tours of the page the person is on. They are shown to people who have seen a tour before.
   A step:  { path, goto, target, icon, title:{bn,en}, text:{bn,en}, cta:[{href|tour, bn, en}] }
     path    regular expression of the page the step belongs to (pathname + query). No path = shows on any page.
     goto    where to go when the person is on another page: a text address or a function returning one (or a Promise).
     target  what to point at: a list of CSS selectors (first visible one wins) or functions returning an element.
             Nothing found (for example on a small phone) = the step is shown in the middle of the screen.
   Keep every sentence short. People who read little will listen to it. */
(function () {
  "use strict";
  var T = function (bn, en) { return { bn: bn, en: en }; };
  function firstProduct() {
    return fetch("/market", { credentials: "same-origin" }).then(function (r) { return r.text(); })
      .then(function (h) { var m = h.match(/href="(\/market\/\d+)"/); return m ? m[1] : "/market"; }).catch(function () { return "/market"; });
  }
  function row(name) {                                                    /* the whole row of a form field, found by the input's name */
    return function () { var i = document.querySelector('[name="' + name + '"]'); return i ? (i.closest(".cb-field, .cb-fl, fieldset") || i) : null; };
  }
  function byText(sel, words) {                                           /* first button/link whose words contain one of these (any language) */
    return function () {
      var all = document.querySelectorAll(sel);
      for (var i = 0; i < all.length; i++) { var t = (all[i].textContent || "").toLowerCase(); for (var j = 0; j < words.length; j++) if (t.indexOf(words[j]) > -1) return all[i]; }
      return null;
    };
  }
  var REG_F = "^/register(\\?as=farmer)?$", REG_C = "^/register\\?as=customer$";

  window.CB_TOURS = {
    /* ================================================ 1. welcome tour (not logged in): no question, 7 easy steps */
    guest: { steps: [
      { icon: "fa-seedling", title: T("চাষীবন্ধুতে স্বাগতম", "Welcome to ChashiBondhu"),
        text: T("এটি কৃষক আর ক্রেতার বাজার। কৃষক এখানে সরাসরি ক্রেতার কাছে ফসল বিক্রি করেন। চলুন, ধীরে ধীরে দেখি।", "This is a market for farmers and buyers. Farmers sell straight to buyers. Let us look around, slowly.") },
      { path: "^/$", goto: "/", target: ["#ai-ask"], icon: "fa-wand-magic-sparkles", title: T("চাষের প্রশ্ন", "Farming questions"),
        text: T("এই ঘরে চাষের প্রশ্ন লিখুন। উত্তর পাবেন।", "Write a farming question in this box. You get an answer.") },
      { path: "^/market($|\\?)", goto: "/market", target: [".cb-filter .cb-search", ".cb-search", "form.cb-filter"], icon: "fa-magnifying-glass", title: T("পণ্য খুঁজুন", "Find produce"),
        text: T("এখানে পণ্যের নাম লিখুন। যেমন: আলু।", "Write the name of the produce here. For example: potato.") },
      { path: "^/market($|\\?)", goto: "/market", target: [".cb-grid .cb-card", ".cb-grid"], icon: "fa-store", title: T("ছবিতে চাপুন", "Tap a picture"),
        text: T("ছবিতে চাপলে দাম আর কৃষকের নাম দেখা যাবে।", "Tap a picture to see the price and the farmer's name.") },
      { path: "^/market/\\d+$", goto: firstProduct, target: [".cb-buy"], icon: "fa-cart-shopping", title: T("কার্টে রাখুন", "Put it in the cart"),
        text: T("কতটুকু লাগবে লিখুন। তারপর \"কার্টে যোগ করুন\" চাপুন।", "Write how much you need. Then press \"Add to cart\".") },
      { path: "^/cart", goto: "/cart", target: ["a.cb-btn[href=\"/checkout\"]", "a[href=\"/checkout\"]"], icon: "fa-receipt", title: T("অর্ডার করুন", "Place the order"),
        text: T("\"অর্ডার করুন\" চাপুন। নাম, ফোন নম্বর আর ঠিকানা দিন। আমরা ফোন করে নিশ্চিত করব। পণ্য হাতে পেয়ে টাকা দেবেন।", "Press \"Checkout\". Give your name, phone number and address. We will phone to confirm. You pay when you get the produce.") },
      { icon: "fa-handshake", title: T("আপনি কি কৃষক?", "Are you a farmer?"),
        text: T("কৃষক হলে বিনা খরচে যোগ দিন। নিজের দামে ফসল বিক্রি করুন। ক্রেতা হলে অ্যাকাউন্ট খুলুন, অর্ডার এক জায়গায় থাকবে।", "If you are a farmer, join for free and sell at your own price. Buyers can open an account to keep orders in one place."),
        cta: [{ tour: "join_farmer", bn: "আমি কৃষক: যোগ দেওয়া দেখান", en: "I am a farmer: show me" }, { tour: "join_customer", bn: "আমি ক্রেতা: যোগ দেওয়া দেখান", en: "I am a buyer: show me" }] }
    ] },

    /* ================================================ join: open an account (opened from the last welcome step, or on the register page) */
    join_farmer: { steps: [
      { path: REG_F, goto: "/register?as=farmer", target: ["form[action=\"/register\"]"], icon: "fa-tractor", title: T("কৃষক হিসেবে যোগ দিন", "Join as a farmer"),
        text: T("বিনা খরচে অ্যাকাউন্ট খুলুন। কয়েকটি ঘর পূরণ করতে হবে।", "Opening an account is free. You fill in a few boxes.") },
      { path: REG_F, goto: "/register?as=farmer", target: ["#full_name"], icon: "fa-user", title: T("আপনার নাম", "Your name"), text: T("এখানে আপনার নাম লিখুন।", "Write your name here.") },
      { path: REG_F, goto: "/register?as=farmer", target: ["#phone"], icon: "fa-phone", title: T("মোবাইল নম্বর", "Mobile number"),
        text: T("আপনার মোবাইল নম্বর লিখুন। এই নম্বর দিয়েই পরে লগইন করবেন।", "Write your mobile number. You will log in with it later.") },
      { path: REG_F, goto: "/register?as=farmer", target: ["input[name=\"password\"]"], icon: "fa-key", title: T("পাসওয়ার্ড", "Password"),
        text: T("একটি গোপন শব্দ বা সংখ্যা দিন। অন্তত ৬টি। চোখের চিহ্নে চাপলে দেখা যাবে।", "Choose a secret word or number, at least 6. Tap the eye to see it.") },
      { path: REG_F, goto: "/register?as=farmer", target: ["form[action=\"/register\"] button[type=\"submit\"]"], icon: "fa-user-plus", title: T("অ্যাকাউন্ট খুলুন", "Create the account"),
        text: T("এই সবুজ বোতাম চাপুন। পরের বার মোবাইল নম্বর আর পাসওয়ার্ড দিয়ে লগইন করবেন।", "Press this green button. Next time log in with your mobile number and password."),
        cta: [{ href: "/login?as=farmer", bn: "লগইন পাতা", en: "Log in page" }] }
    ] },
    join_customer: { steps: [
      { path: REG_C, goto: "/register?as=customer", target: ["form[action=\"/register/customer\"]"], icon: "fa-basket-shopping", title: T("ক্রেতা হিসেবে যোগ দিন", "Join as a buyer"),
        text: T("বিনা খরচে অ্যাকাউন্ট খুলুন। আপনার অর্ডার এক জায়গায় থাকবে।", "Opening an account is free. Your orders stay in one place.") },
      { path: REG_C, goto: "/register?as=customer", target: ["#full_name"], icon: "fa-user", title: T("আপনার নাম", "Your name"), text: T("এখানে আপনার নাম লিখুন।", "Write your name here.") },
      { path: REG_C, goto: "/register?as=customer", target: ["#phone"], icon: "fa-phone", title: T("মোবাইল নম্বর", "Mobile number"),
        text: T("অর্ডার নিশ্চিত করতে আমরা এই নম্বরে ফোন করব।", "We phone this number to confirm your orders.") },
      { path: REG_C, goto: "/register?as=customer", target: ["#email", "input[name=\"email\"]"], icon: "fa-envelope", title: T("ইমেইল", "Email"),
        text: T("এই ইমেইল দিয়ে লগইন করবেন। যেমন: name@gmail.com", "You will log in with this email. For example: name@gmail.com") },
      { path: REG_C, goto: "/register?as=customer", target: ["input[name=\"password\"]"], icon: "fa-key", title: T("পাসওয়ার্ড", "Password"),
        text: T("একটি গোপন শব্দ বা সংখ্যা দিন। অন্তত ৬টি।", "Choose a secret word or number, at least 6.") },
      { path: REG_C, goto: "/register?as=customer", target: ["form[action=\"/register/customer\"] button[type=\"submit\"]"], icon: "fa-user-plus", title: T("অ্যাকাউন্ট খুলুন", "Create the account"),
        text: T("এই সবুজ বোতাম চাপুন। হয়ে গেলে বাজারে কিনতে পারবেন।", "Press this green button. Then you can buy in the market."),
        cta: [{ href: "/market", bn: "বাজার দেখুন", en: "Browse the market" }] }
    ] },

    /* ================================================ 2. logged-in farmer: 9 steps */
    farmer: { steps: [
      { path: "^/farmer$", goto: "/farmer", icon: "fa-tractor", title: T("আপনার পাতা", "Your page"),
        text: T("এটি আপনার নিজের পাতা। এখান থেকে পণ্য বিক্রি করবেন আর অর্ডার দেখবেন। চলুন, একটি পণ্য যোগ করা দেখি।", "This is your own page. Here you sell produce and see orders. Let us see how to add a product.") },
      { path: "^/farmer$", goto: "/farmer", target: [".cb-side a[href=\"/farmer/listings/new\"]", "a.cb-qa[href=\"/farmer/listings/new\"]", ".cb-quick a[href=\"/farmer/listings/new\"]", "a[href=\"/farmer/listings/new\"]"], icon: "fa-circle-plus", title: T("পণ্য যোগ করুন", "Add a product"),
        text: T("বিক্রি করতে চাইলে এখানে চাপুন।", "To sell something, tap here.") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: [row("listing_type")], icon: "fa-seedling", title: T("এখন আছে, না আগাম?", "Ready now or later?"),
        text: T("ফসল তোলা থাকলে \"এখন আছে\" বেছে নিন। ফসল মাঠে থাকলে \"আগাম ফসল\" বেছে নিন।", "If it is already harvested choose \"Available now\". If it is still in the field choose \"Expected harvest\".") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: ["#title"], icon: "fa-pen", title: T("পণ্যের নাম", "Name of the produce"),
        text: T("পণ্যের নাম লিখুন। যেমন: আলু।", "Write the name. For example: potato.") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: ["#price"], icon: "fa-bangladeshi-taka-sign", title: T("দাম", "Price"),
        text: T("প্রতি কেজি কত টাকা, লিখুন। দাম আপনি নিজে ঠিক করেন।", "Write the price per kg. You decide the price.") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: ["#image", "input[type=\"file\"]"], icon: "fa-camera", title: T("ছবি", "Photo"),
        text: T("পণ্যের পরিষ্কার ছবি দিন। দিনের আলোতে তুললে ভালো হয়।", "Add a clear photo. It is best in daylight.") },
      { path: "^/farmer/listings/new", goto: "/farmer/listings/new", target: ["form[data-preview-form] button[type=\"submit\"]"], icon: "fa-eye", title: T("প্রকাশ করুন", "Publish"),
        text: T("এই বোতাম চাপুন। আগে দেখে নিতে পারবেন, তারপর প্রকাশ হবে। নেট না থাকলে \"ফোনে রাখুন\" চাপুন।", "Press this button. You see a preview first, then it is published. With no internet press \"Keep on phone only\".") },
      { path: "^/farmer/orders", goto: "/farmer/orders", target: [".cb-cardlist", ".cb-empty-box"], icon: "fa-receipt", title: T("অর্ডার", "Orders"),
        text: T("ক্রেতা অর্ডার দিলে এখানে দেখবেন। \"নিশ্চিত\" চাপুন।", "When a buyer orders, you see it here. Press \"Confirm\".") },
      { icon: "fa-wand-magic-sparkles", target: ["a.cb-ai-link"], title: T("প্রশ্ন করুন", "Ask a question"),
        text: T("চাষের সমস্যা হলে ওপরের \"AI সহায়তা\" চাপুন। প্রশ্ন লিখুন বা পাতার ছবি দিন।", "If you have a farming problem, press \"AI help\" at the top. Write a question or send a leaf photo."),
        cta: [{ href: "/farmer", bn: "আমার পাতায় ফিরুন", en: "Back to my page" }] }
    ] },

    /* ================================================ 2. logged-in customer: 6 steps */
    customer: { steps: [
      { path: "^/customer$", goto: "/customer", icon: "fa-basket-shopping", title: T("আপনার পাতা", "Your page"),
        text: T("এটি আপনার নিজের পাতা। এখানে আপনার অর্ডার দেখবেন। চলুন, কীভাবে কিনতে হয় দেখি।", "This is your own page. Here you see your orders. Let us see how to buy.") },
      { path: "^/market($|\\?)", goto: "/market", target: [".cb-filter .cb-search", ".cb-search", "form.cb-filter"], icon: "fa-magnifying-glass", title: T("পণ্য খুঁজুন", "Find produce"),
        text: T("এখানে পণ্যের নাম লিখুন। যেমন: আলু।", "Write the name of the produce here. For example: potato.") },
      { path: "^/market/\\d+$", goto: firstProduct, target: [".cb-buy"], icon: "fa-cart-shopping", title: T("কার্টে রাখুন", "Put it in the cart"),
        text: T("কতটুকু লাগবে লিখুন। তারপর \"কার্টে যোগ করুন\" চাপুন।", "Write how much you need. Then press \"Add to cart\".") },
      { path: "^/cart", goto: "/cart", target: ["a.cb-btn[href=\"/checkout\"]", "a[href=\"/checkout\"]"], icon: "fa-receipt", title: T("অর্ডার করুন", "Place the order"),
        text: T("\"অর্ডার করুন\" চাপুন। ঠিকানা আর ফোন নম্বর দিন। পণ্য হাতে পেয়ে টাকা দেবেন।", "Press \"Checkout\". Give your address and phone number. You pay when you get the produce.") },
      { path: "^/customer/orders", goto: "/customer/orders", target: [".cb-cardlist", ".cb-empty-box"], icon: "fa-route", title: T("আমার অর্ডার", "My orders"),
        text: T("এখানে অর্ডারের অবস্থা দেখবেন: অপেক্ষমাণ, নিশ্চিত, পাঠানো হয়েছে, সম্পন্ন।", "Here you see the order status: Pending, Confirmed, Shipped, Completed.") },
      { icon: "fa-heart", title: T("সমস্যা হলে", "If there is a problem"),
        text: T("কোনো সমস্যা হলে \"অভিযোগ\" পাতায় জানান, অথবা আমাদের ফোন করুন। ঘুরে দেখা শেষ!", "If something goes wrong, tell us on the Complaints page or phone us. The tour is finished!"),
        cta: [{ href: "/customer", bn: "আমার পাতায় যান", en: "Go to my page" }] }
    ] },

    /* ================================================ 3. "this page" tours (for people who already saw a tour) */
    p_home: { context: true, steps: [
      { target: ["#ai-ask", ".cb-hero2-ask", ".cb-ask"], icon: "fa-wand-magic-sparkles", title: T("চাষের প্রশ্ন", "Farming questions"), text: T("এই ঘরে চাষের প্রশ্ন লিখুন। উত্তর পাবেন।", "Write a farming question in this box. You get an answer.") },
      { target: ["#market .cb-search", "#market form", "#market"], icon: "fa-magnifying-glass", title: T("পণ্য খুঁজুন", "Find produce"), text: T("এখানে পণ্য খুঁজুন। নিচে কিছু পণ্য দেখা যাচ্ছে।", "Search for produce here. Some produce is shown below.") },
      { target: [".cb-login-btn", ".cb-nav summary", ".cb-nav .cb-user"], icon: "fa-right-to-bracket", title: T("লগইন বা যোগ দিন", "Log in or join"), text: T("এখানে লগইন করুন বা নতুন অ্যাকাউন্ট খুলুন।", "Log in here or open a new account.") }
    ] },
    p_market: { context: true, steps: [
      { target: [".cb-filter .cb-search", ".cb-search", "form.cb-filter"], icon: "fa-magnifying-glass", title: T("খুঁজুন", "Search"), text: T("পণ্যের নাম লিখে খুঁজুন। যেমন: আলু।", "Write the name of the produce. For example: potato.") },
      { target: [".cb-filter .cb-select", ".cb-filter select", ".cb-cats"], icon: "fa-filter", title: T("বেছে নিন", "Choose"), text: T("ধরন বা ফসল বেছে নিলে শুধু সেগুলো দেখাবে।", "Choose a type or a crop to see only those.") },
      { target: [".cb-grid .cb-card", ".cb-grid"], icon: "fa-store", title: T("ছবিতে চাপুন", "Tap a picture"), text: T("ছবিতে চাপলে দাম আর কৃষকের নাম দেখা যাবে।", "Tap a picture to see the price and the farmer's name.") }
    ] },
    p_product: { context: true, steps: [
      { target: [".cb-facts-list"], icon: "fa-tractor", title: T("কৃষক ও এলাকা", "Farmer and area"), text: T("এখানে কৃষকের নাম, এলাকা আর কত পণ্য আছে দেখুন।", "See the farmer, the area and how much is in stock.") },
      { target: [".cb-buy"], icon: "fa-cart-shopping", title: T("কার্টে রাখুন", "Put it in the cart"), text: T("কতটুকু লাগবে লিখুন। তারপর \"কার্টে যোগ করুন\" চাপুন।", "Write how much you need. Then press \"Add to cart\".") },
      { target: [byText("form[action=\"/compare/toggle\"] button, a", ["compare", "তুলনা"]), "form[action=\"/compare/toggle\"]"], icon: "fa-scale-balanced", title: T("তুলনা করুন", "Compare"), text: T("আরও পণ্যের সাথে দাম মিলিয়ে দেখতে \"তুলনায় যোগ করুন\" চাপুন।", "To compare with other produce, press \"Add to compare\".") }
    ] },
    p_cart: { context: true, steps: [
      { target: [".cb-cardlist", ".cb-box"], icon: "fa-cart-shopping", title: T("আপনার কার্ট", "Your cart"), text: T("এখানে বাছাই করা পণ্য দেখা যায়। পরিমাণ বদলাতে বা বাদ দিতে পারবেন।", "Your chosen produce is here. You can change the amount or remove it.") },
      { target: ["a.cb-btn[href=\"/checkout\"]", "a[href=\"/checkout\"]"], icon: "fa-receipt", title: T("অর্ডার করুন", "Place the order"), text: T("ঠিক থাকলে \"অর্ডার করুন\" চাপুন।", "If everything is right, press \"Checkout\".") }
    ] },
    p_checkout: { context: true, steps: [
      { target: ["#full_name", row("full_name")], icon: "fa-user", title: T("আপনার নাম", "Your name"), text: T("এখানে আপনার নাম লিখুন।", "Write your name here.") },
      { target: ["#phone"], icon: "fa-phone", title: T("ফোন নম্বর", "Phone number"), text: T("ঠিক ফোন নম্বর দিন। আমরা ফোন করে অর্ডার নিশ্চিত করব।", "Give the right phone number. We call to confirm the order.") },
      { target: ["#delivery_address"], icon: "fa-location-dot", title: T("ঠিকানা", "Address"), text: T("কোথায় পণ্য পাঠাতে হবে, লিখুন।", "Write where the produce should be sent.") },
      { target: ["form[action=\"/checkout\"] button[type=\"submit\"]", "form button.cb-btn-main"], icon: "fa-check", title: T("অর্ডার দিন", "Send the order"), text: T("এই বোতাম চাপুন। পণ্য হাতে পেয়ে টাকা দেবেন।", "Press this button. You pay when you get the produce.") }
    ] },
    p_login: { context: true, steps: [
      { target: [".cb-roletabs"], icon: "fa-users", title: T("আপনি কে?", "Who are you?"), text: T("কৃষক হলে \"কৃষক\", ক্রেতা হলে \"ক্রেতা\" চাপুন।", "Press \"Farmer\" or \"Customer\".") },
      { target: ["#phone", "#email"], icon: "fa-phone", title: T("নম্বর বা ইমেইল", "Phone or email"), text: T("কৃষক মোবাইল নম্বর লিখবেন। ক্রেতা ইমেইল লিখবেন।", "Farmers write the mobile number. Customers write the email.") },
      { target: ["input[name=\"password\"]"], icon: "fa-key", title: T("পাসওয়ার্ড", "Password"), text: T("আপনার পাসওয়ার্ড লিখুন। চোখের চিহ্নে চাপলে দেখা যাবে।", "Write your password. Tap the eye to see it.") },
      { target: ["form[action=\"/login\"] button[type=\"submit\"]"], icon: "fa-right-to-bracket", title: T("লগইন", "Log in"), text: T("এই বোতাম চাপুন। পাসওয়ার্ড ভুলে গেলে \"পাসওয়ার্ড ভুলে গেছেন?\" চাপুন।", "Press this button. If you forgot your password press \"Forgot password?\".") }
    ] },
    p_farmer: { context: true, steps: [
      { target: [".cb-kpis", ".cb-banner"], icon: "fa-chart-line", title: T("এক নজরে", "At a glance"), text: T("এখানে আপনার পণ্য, অর্ডার আর আয়ের সংখ্যা দেখা যায়।", "Your products, orders and earnings are shown here.") },
      { target: [".cb-side a[href=\"/farmer/listings/new\"]", "a.cb-qa[href=\"/farmer/listings/new\"]", "a[href=\"/farmer/listings/new\"]"], icon: "fa-circle-plus", title: T("পণ্য যোগ করুন", "Add a product"), text: T("নতুন পণ্য বিক্রি করতে এখানে চাপুন।", "Tap here to sell new produce.") },
      { target: [".cb-side a[href=\"/farmer/orders\"]", "a.cb-qa[href=\"/farmer/orders\"]", "a[href=\"/farmer/orders\"]"], icon: "fa-receipt", title: T("অর্ডার", "Orders"), text: T("ক্রেতার অর্ডার এখানে দেখবেন।", "You see buyers' orders here.") },
      { target: ["#dashQ", ".cb-ask", "a.cb-ai-link"], icon: "fa-wand-magic-sparkles", title: T("প্রশ্ন করুন", "Ask a question"), text: T("চাষের প্রশ্ন এখানে লিখুন।", "Write a farming question here.") }
    ] },
    p_add: { context: true, steps: [
      { target: [row("listing_type")], icon: "fa-seedling", title: T("এখন আছে, না আগাম?", "Ready now or later?"), text: T("ফসল তোলা থাকলে \"এখন আছে\"। মাঠে থাকলে \"আগাম ফসল\"।", "Harvested: \"Available now\". Still in the field: \"Expected harvest\".") },
      { target: ["#title"], icon: "fa-pen", title: T("পণ্যের নাম", "Name"), text: T("পণ্যের নাম লিখুন। যেমন: আলু।", "Write the name. For example: potato.") },
      { target: ["#price"], icon: "fa-bangladeshi-taka-sign", title: T("দাম", "Price"), text: T("প্রতি কেজি কত টাকা, লিখুন। দাম আপনি নিজে ঠিক করেন।", "Write the price per kg. You decide the price.") },
      { target: ["#image", "input[type=\"file\"]"], icon: "fa-camera", title: T("ছবি", "Photo"), text: T("পণ্যের পরিষ্কার ছবি দিন। দিনের আলোতে তুললে ভালো।", "Add a clear photo. Daylight is best.") },
      { target: ["form[data-preview-form] button[type=\"submit\"]"], icon: "fa-eye", title: T("প্রকাশ করুন", "Publish"), text: T("এই বোতাম চাপুন। আগে দেখে নিতে পারবেন। নেট না থাকলে \"ফোনে রাখুন\" চাপুন।", "Press this button. You see a preview first. With no internet press \"Keep on phone only\".") }
    ] },
    p_mylist: { context: true, steps: [
      { target: [".cb-cardlist", ".cb-empty-box"], icon: "fa-store", title: T("আমার পণ্য", "My products"), text: T("আপনার সব পণ্য এখানে। দাম বা পরিমাণ বদলাতে পণ্যে চাপুন।", "All your products are here. Tap one to change its price or amount.") },
      { target: ["a.cb-btn-main[href=\"/farmer/listings/new\"]", "a[href=\"/farmer/listings/new\"]"], icon: "fa-circle-plus", title: T("নতুন পণ্য", "New product"), text: T("আরেকটি পণ্য বিক্রি করতে এখানে চাপুন।", "Tap here to sell another product.") }
    ] },
    p_orders: { context: true, steps: [
      { target: [".cb-cardlist", ".cb-empty-box"], icon: "fa-receipt", title: T("অর্ডার", "Orders"), text: T("ক্রেতার অর্ডার এখানে আসে। কোনো অর্ডার না থাকলে এই ঘরটি ফাঁকা থাকে।", "Buyers' orders arrive here. If there are none this stays empty.") },
      { target: [byText(".cb-cardlist button, .cb-cardlist a", ["confirm", "নিশ্চিত"])], icon: "fa-check", title: T("নিশ্চিত করুন", "Confirm"), text: T("অর্ডার ঠিক থাকলে \"নিশ্চিত\" চাপুন। না পারলে \"বাতিল\" চাপুন।", "If the order is fine, press \"Confirm\". If you cannot, press \"Reject\".") }
    ] },
    p_prices: { context: true, steps: [
      { target: [".cb-tablewrap", ".cb-table", ".cb-empty-box"], icon: "fa-chart-line", title: T("বাজার দর", "Market prices"), text: T("এখানে দেখুন বাজারে এখন কত দাম চলছে। দাম ঠিক করার আগে দেখে নিন।", "See the current market prices here. Look before you set your price.") }
    ] },
    p_farm: { context: true, steps: [
      { target: ["form[action=\"/farmer/farm/plots\"]", "#plot", ".cb-add"], icon: "fa-wheat-awn", title: T("জমি", "Your land"), text: T("কোন জমি আছে, এখানে লিখে রাখুন।", "Write down your land here.") },
      { target: ["form[action=\"/farmer/farm/plantings\"]", "#crop"], icon: "fa-seedling", title: T("ফসল", "Your crop"), text: T("কোন জমিতে কী লাগিয়েছেন আর কবে তুলবেন, লিখে রাখুন।", "Write what you planted where and when you will harvest.") }
    ] },
    p_customer: { context: true, steps: [
      { target: [".cb-banner", ".cb-idcard"], icon: "fa-basket-shopping", title: T("আপনার পাতা", "Your page"), text: T("এখানে আপনার নাম আর অর্ডারের সংখ্যা দেখা যায়।", "Your name and number of orders are shown here.") },
      { target: [".cb-kpis", ".cb-kpi"], icon: "fa-chart-line", title: T("এক নজরে", "At a glance"), text: T("অর্ডার আর প্রিয় পণ্যের হিসাব এখানে।", "Your orders and favourites are counted here.") },
      { target: [".cb-side a[href=\"/customer/orders\"]", "a[href=\"/customer/orders\"]"], icon: "fa-route", title: T("আমার অর্ডার", "My orders"), text: T("অর্ডারের অবস্থা দেখতে এখানে চাপুন।", "Tap here to see the status of your orders.") }
    ] },
    p_corders: { context: true, steps: [
      { target: [".cb-cardlist", ".cb-empty-box"], icon: "fa-route", title: T("আমার অর্ডার", "My orders"), text: T("অর্ডারের অবস্থা: অপেক্ষমাণ, নিশ্চিত, পাঠানো হয়েছে, সম্পন্ন। অপেক্ষমাণ থাকলে বাতিল করা যায়।", "Status: Pending, Confirmed, Shipped, Completed. You can cancel while it is pending.") }
    ] },
    p_requests: { context: true, steps: [
      { target: ["form.cb-form", ".cb-box", ".cb-empty-box"], icon: "fa-handshake", title: T("আগাম চাহিদা", "Ask in advance"), text: T("যে ফসল এখনো বাজারে নেই, তার চাহিদা এখানে জানান। কৃষক আগ্রহ দেখালে জানতে পারবেন।", "Ask here for a crop that is not in the market yet. You hear when a farmer is interested.") }
    ] },
    p_articles: { context: true, steps: [
      { target: [".al-chips", ".cb-chips"], icon: "fa-filter", title: T("বেছে নিন", "Choose"), text: T("লেখা, খবর বা ভিডিও বেছে নিন।", "Choose articles, news or videos.") },
      { target: [".al-grid .al-card", ".al-grid", ".cb-list"], icon: "fa-book-open", title: T("পড়ুন", "Read"), text: T("পড়তে বা দেখতে যেকোনো একটিতে চাপুন।", "Tap any one to read or watch it.") }
    ] },
    p_contact: { context: true, steps: [
      { target: ["a[href^=\"tel:\"]"], icon: "fa-phone", title: T("ফোন করুন", "Call us"), text: T("এখানে চাপলে সরাসরি আমাদের ফোন করা যায়।", "Tap here to call us directly.") },
      { target: ["#ctMsg", "form.pg-form", "form[action=\"/contact\"]"], icon: "fa-paper-plane", title: T("বার্তা লিখুন", "Write a message"), text: T("আপনার কথা এখানে লিখে পাঠান। আমরা উত্তর দেব।", "Write your message here and send it. We will reply.") }
    ] }
  };

  /* which "this page" tour belongs to which page (first match wins; a function can pick the tour) */
  window.CB_PAGES = [
    ["^/farmer/listings/new", "p_add"], ["^/farmer/listings/\\d+", "p_add"], ["^/farmer/listings", "p_mylist"],
    ["^/farmer/orders", "p_orders"], ["^/farmer/prices", "p_prices"], ["^/farmer/farm", "p_farm"], ["^/farmer$", "p_farmer"],
    ["^/customer/orders", "p_corders"], ["^/customer$", "p_customer"], ["^/requests", "p_requests"],
    ["^/market/\\d+$", "p_product"], ["^/market($|\\?)", "p_market"], ["^/cart", "p_cart"], ["^/checkout", "p_checkout"],
    ["^/login", "p_login"], ["^/register", function () { return /as=customer/.test(location.search) ? "join_customer" : "join_farmer"; }],
    ["^/articles", "p_articles"], ["^/contact", "p_contact"], ["^/$", "p_home"]
  ];
})();
