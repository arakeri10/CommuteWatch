const db = require('../dbClient')

module.exports = {
  create: (user, callback) => {
    // Check parameters
    if(!user.username)
      return callback(new Error("Wrong user parameters"), null)
    // Create User schema
    const userObj = {
      firstname: user.firstname,
      lastname: user.lastname,
    }
    // Save to DB
    db.exists(user.username, (error, exists) => {
      if (error) return callback(error, null)
      if(exists) return callback(new Error("User already exist"), null)

      db.hmset(user.username, userObj, (err, res) => {
        if (err) return callback(err, null)
        return callback(null, res) // Return callback
      })
    })

  },
  get: (username, callback) => {
    if (!username)
      return callback(new Error("Wrong user parameters"), null)

    db.exists(username, (err, res) => {
      if (err) return callback(err, null)
      if (!res) return callback(new Error("User don't exist"), null)

      db.hgetall(username, (err, res) => {
        if (err) return callback(err, null)
        if (!res || !res.length) return callback(null, res)
        return callback(null, res)
      })


    })
  }
}
